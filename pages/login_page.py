"""DIGGLE login page object with encrypted credential persistence."""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import messagebox, ttk

import keyring
from cryptography.fernet import Fernet, InvalidToken
from dotenv import dotenv_values, set_key
from playwright.sync_api import Page

from config.config import ENV_FILE, settings
from core.logger import logger

USER_KEY = "DIGGLE__USER"
PASSWORD_KEY = "DIGGLE__PASSWORD"
KEYRING_SERVICE = "diggle-playwright"
KEYRING_ACCOUNT = "credential-encryption-key"


class CredentialError(RuntimeError):
    """認証情報を安全に取得できない場合の例外。"""


class LoginPage:
    """DIGGLEログイン画面を操作するPage Object。"""

    def __init__(self, page: Page):
        """Playwrightのページを保持する。"""
        self.page = page

    def login(
        self,
        url: str,
        user_id: str | None = None,
        password: str | None = None,
    ) -> None:
        """.envの認証情報を復号してDIGGLEへログインする。"""

        saved_user, saved_password = self._load_credentials()

        if not saved_user or not saved_password:
            saved_user, saved_password = self._prompt_credentials(
                saved_user or user_id or "",
                password or "",
            )
            self._save_credentials(saved_user, saved_password)

        while True:
            try:
                self.page.goto(url, wait_until="domcontentloaded")

                self.page.locator("#user_email").fill(saved_user)
                self.page.locator("#user_password").fill(saved_password)

                login_button = self.page.locator('input[value="ログイン"]')
                login_button.wait_for(state="visible")
                login_button.click()

                # ログイン成功判定
                self.page.locator('img[alt="Diggle Dashboard"]').wait_for(
                    state="visible",
                    timeout=settings.diggle.timeout_ms,
                )

                logger.info("ログイン成功")
                return

            except Exception as ex:
                logger.warning(
                    f"ログインに失敗しました。認証情報を再入力してください。 "
                    f"error={type(ex).__name__}"
                )

                try:
                    saved_user, saved_password = self._prompt_credentials(
                        initial_user_id=saved_user,
                        initial_password="",
                    )

                    self._save_credentials(saved_user, saved_password)

                except CredentialError:
                    logger.error("ログイン情報入力がキャンセルされました")
                    raise

    @staticmethod
    def _load_credentials() -> tuple[str, str]:
        """.envからIDを読み、暗号化パスワードを復号する。"""
        values = dotenv_values(ENV_FILE)
        user_id = (values.get(USER_KEY) or "").strip()
        token = (values.get(PASSWORD_KEY) or "").strip()
        if not user_id or not token:
            return "", ""
        try:
            key = keyring.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
        except keyring.errors.KeyringError:
            logger.warning("OS資格情報ストアから暗号鍵を取得できませんでした")
            return user_id, ""
        if not key:
            logger.warning("暗号鍵が未登録のため、認証情報の再入力が必要です")
            return user_id, ""
        try:
            plain = Fernet(key.encode("ascii")).decrypt(token.encode("ascii"))
            return user_id, plain.decode("utf-8")
        except (InvalidToken, ValueError, UnicodeError):
            logger.warning("保存済みパスワードを復号できませんでした")
            return user_id, ""

    @staticmethod
    def _save_credentials(user_id: str, password: str) -> None:
        """IDと暗号化パスワードを.envへ保存する。暗号鍵はOS側へ保存する。"""
        ENV_FILE.touch(mode=0o600, exist_ok=True)
        try:
            key = keyring.get_password(KEYRING_SERVICE, KEYRING_ACCOUNT)
            if not key:
                key = Fernet.generate_key().decode("ascii")
                keyring.set_password(KEYRING_SERVICE, KEYRING_ACCOUNT, key)
        except keyring.errors.KeyringError as exc:
            raise CredentialError("OS資格情報ストアに暗号鍵を保存できませんでした") from exc

        token = Fernet(key.encode("ascii")).encrypt(password.encode("utf-8"))
        set_key(str(ENV_FILE), USER_KEY, user_id, quote_mode="always")
        set_key(str(ENV_FILE), PASSWORD_KEY, token.decode("ascii"), quote_mode="always")
        try:
            os.chmod(ENV_FILE, 0o600)
        except OSError:
            logger.debug(".envのファイル権限変更をスキップしました")
        logger.info("DIGGLE認証情報を保存しました")

    @staticmethod
    def _prompt_credentials(
        initial_user_id: str = "", initial_password: str = ""
    ) -> tuple[str, str]:
        """IDとパスワードの入力GUIを表示する。"""
        result: dict[str, str] = {}
        root = tk.Tk()
        root.title("DIGGLE ログイン情報")
        root.resizable(False, False)
        frame = ttk.Frame(root, padding=16)
        frame.grid(row=0, column=0)

        ttk.Label(frame, text="ログインID").grid(row=0, column=0, padx=(0, 12), pady=6)
        user_entry = ttk.Entry(frame, width=38)
        user_entry.grid(row=0, column=1, pady=6)
        user_entry.insert(0, initial_user_id)

        ttk.Label(frame, text="パスワード").grid(row=1, column=0, padx=(0, 12), pady=6)
        password_entry = ttk.Entry(frame, width=38, show="*")
        password_entry.grid(row=1, column=1, pady=6)
        password_entry.insert(0, initial_password)

        def submit() -> None:
            """入力値を検証して確定する。"""
            entered_user = user_entry.get().strip()
            entered_password = password_entry.get()
            if not entered_user or not entered_password:
                messagebox.showwarning(
                    "入力不足", "ログインIDとパスワードを入力してください。", parent=root
                )
                return
            result.update(user_id=entered_user, password=entered_password)
            root.destroy()

        def cancel() -> None:
            """入力を保存せず終了する。"""
            root.destroy()

        buttons = ttk.Frame(frame)
        buttons.grid(row=2, column=0, columnspan=2, pady=(14, 0), sticky="e")
        ttk.Button(buttons, text="キャンセル", command=cancel).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(buttons, text="保存してログイン", command=submit).grid(row=0, column=1)
        root.bind("<Return>", lambda _event: submit())
        root.bind("<Escape>", lambda _event: cancel())
        root.protocol("WM_DELETE_WINDOW", cancel)
        (password_entry if initial_user_id else user_entry).focus_set()
        root.update_idletasks()
        root.eval("tk::PlaceWindow . center")
        root.mainloop()

        if "user_id" not in result:
            raise CredentialError("DIGGLE認証情報の入力がキャンセルされました")
        return result["user_id"], result["password"]