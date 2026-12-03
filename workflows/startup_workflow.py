"""No.1 起動処理と認証準備を担当するワークフローモジュール。"""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import tkinter as tk
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import messagebox, ttk

from playwright.async_api import (
    BrowserContext,
    Page,
    Playwright,
)
from playwright.async_api import (
    Error as PlaywrightError,
)

from config.config import settings
from config.constants import TARGET_MONTH_FORMAT
from config.process_status import ProcessCategory, ProcessState
from core.execution_status_window import execution_status
from core.logger import logger
from pages.google_login_page import GoogleAuthenticationState, GoogleLoginPage
from pages.login_page import AuthenticationState, LoginPage
from services.process_status_service import ProcessStatusService
from workflows.backlog_workflows import BACKLOG_DEFINITIONS


@dataclass(frozen=True, slots=True)
class ExecutionSelection:
    """画面で確定された対象年月と実行対象。"""

    target_month: date
    selected_categories: tuple[ProcessCategory, ...]


def previous_month(base_date: date) -> date:
    """基準日の前月末日を返す。"""
    return base_date.replace(day=1) - timedelta(days=1)


def parse_target_month(value: str) -> date:
    """yyyy-MM文字列を対象月の1日へ変換する。"""
    normalized_value = value.strip()
    target_month = datetime.strptime(normalized_value, TARGET_MONTH_FORMAT).date()
    if target_month.strftime(TARGET_MONTH_FORMAT) != normalized_value:
        raise ValueError("年月はゼロ埋めしたyyyy-MM形式で入力してください。")
    return target_month.replace(day=1)


class StartupWorkflow:
    """対象選択、Google認証、DIGGLE認証を順に実行する。"""

    def __init__(self, status_service: ProcessStatusService) -> None:
        """ステータスサービスを受け取って初期化する。"""
        self._status_service = status_service

    def select_execution_targets(self) -> ExecutionSelection | None:
        """対象年月と実行するステータス管理項目をGUIで選択する。"""
        root = tk.Tk()
        root.title("DIGGLE月次業務")
        root.resizable(False, False)
        result: ExecutionSelection | None = None
        month_value = tk.StringVar(
            value=previous_month(date.today()).strftime(TARGET_MONTH_FORMAT)
        )
        definition_by_category = {
            definition.category: definition
            for definition in BACKLOG_DEFINITIONS
            if definition.status_managed
        }
        definitions = tuple(
            definition_by_category[category]
            for category in ProcessCategory
            if category in definition_by_category
        )
        check_values = {
            definition.category: tk.BooleanVar(value=True)
            for definition in definitions
        }
        status_labels: dict[ProcessCategory, ttk.Label] = {}
        loaded_month: date | None = None

        frame = ttk.Frame(root, padding=16)
        frame.grid(row=0, column=0, sticky="nsew")
        ttk.Label(frame, text="処理対象年月（YYYY-MM）").grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        month_entry = ttk.Entry(frame, textvariable=month_value, width=14)
        month_entry.grid(row=1, column=0, sticky="w", pady=(4, 12))
        process_frame = ttk.LabelFrame(
            frame,
            text="ステータス管理項目",
            padding=10,
        )
        process_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
        ttk.Label(process_frame, text="実行").grid(
            row=0, column=0, padx=(0, 10)
        )
        ttk.Label(process_frame, text="処理").grid(
            row=0, column=1, sticky="w"
        )
        ttk.Label(process_frame, text="現在の状態").grid(
            row=0, column=2, padx=(24, 0)
        )

        for row_index, definition in enumerate(definitions, start=1):
            ttk.Checkbutton(
                process_frame,
                variable=check_values[definition.category],
            ).grid(row=row_index, column=0)
            ttk.Label(process_frame, text=definition.feature_name).grid(
                row=row_index,
                column=1,
                sticky="w",
                pady=4,
            )
            label = ttk.Label(
                process_frame,
                text=ProcessState.NOT_PROCESSED.value,
            )
            label.grid(row=row_index, column=2, padx=(24, 0), sticky="w")
            status_labels[definition.category] = label

        def load_status(*_args: object) -> bool:
            """入力年月の状態を読み込み、表示と初期チェックを更新する。"""
            nonlocal loaded_month
            try:
                target_month = parse_target_month(month_value.get())
                target_month_text = target_month.strftime(TARGET_MONTH_FORMAT)
                process_status = self._status_service.load_or_create(
                    target_month_text
                )
            except ValueError:
                return False
            except RuntimeError as exc:
                messagebox.showerror(
                    "ステータス読込エラー",
                    str(exc),
                    parent=root,
                )
                return False

            loaded_month = target_month
            for definition in definitions:
                state = process_status.get(definition.category)
                status_labels[definition.category].configure(text=state.value)
                check_values[definition.category].set(
                    state is ProcessState.NOT_PROCESSED
                )
            return True

        def submit() -> None:
            """入力を検証し、選択結果を確定する。"""
            nonlocal result
            try:
                target_month = parse_target_month(month_value.get())
            except ValueError:
                messagebox.showerror(
                    "入力エラー",
                    "yyyy-MM形式で正しい年月を入力してください。\n例: 2026-09",
                    parent=root,
                )
                month_entry.focus_set()
                return

            if loaded_month != target_month and not load_status():
                return
            selected = tuple(
                definition.category
                for definition in definitions
                if check_values[definition.category].get()
            )
            if not selected:
                messagebox.showerror(
                    "入力エラー",
                    "実行対象を1件以上選択してください。",
                    parent=root,
                )
                return
            result = ExecutionSelection(target_month, selected)
            root.destroy()
            execution_status.start(
                f"{target_month.strftime(TARGET_MONTH_FORMAT)} の処理を開始しています。"
            )

        ttk.Button(frame, text="ステータス再読込", command=load_status).grid(
            row=1,
            column=1,
            sticky="e",
            pady=(4, 12),
        )
        button_frame = ttk.Frame(frame)
        button_frame.grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="e",
            pady=(14, 0),
        )
        ttk.Button(
            button_frame,
            text="キャンセル",
            command=root.destroy,
        ).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(button_frame, text="実行", command=submit).grid(
            row=0,
            column=1,
        )
        month_entry.bind("<FocusOut>", load_status)
        month_entry.bind("<Return>", load_status)
        root.protocol("WM_DELETE_WINDOW", root.destroy)
        load_status()
        month_entry.focus_set()
        root.mainloop()
        return result

    async def launch_chrome(
        self,
        playwright: Playwright,
        *,
        headless: bool,
    ) -> BrowserContext:
        """専用永続プロファイルでChrome本体を起動する。"""
        user_data_dir = Path(settings.browser.user_data_dir)
        user_data_dir.mkdir(parents=True, exist_ok=True)
        launch_options: dict[str, object] = {
            "user_data_dir": str(user_data_dir),
            "headless": headless,
            "accept_downloads": True,
            "slow_mo": settings.browser.slow_mo_ms,
            "channel": settings.browser.channel,
            "ignore_default_args": ["--no-sandbox"],
        }
        if settings.browser.executable_path is not None:
            launch_options["executable_path"] = str(
                settings.browser.executable_path
            )
        context = await playwright.chromium.launch_persistent_context(
            **launch_options
        )
        context.set_default_timeout(settings.diggle.timeout_ms)
        context.set_default_navigation_timeout(
            settings.diggle.navigation_timeout_ms
        )
        return context

    async def close_context_safely(
        self,
        context: BrowserContext | None,
    ) -> None:
        """BrowserContextを安全に閉じる。"""
        if context is None:
            return
        try:
            await context.close()
        except PlaywrightError as exc:
            logger.debug("BrowserContextはすでに終了しています: %s", exc)

    async def get_page(self, context: BrowserContext) -> Page:
        """先頭ページ、または新規ページを返す。"""
        return context.pages[0] if context.pages else await context.new_page()

    def resolve_chrome_executable(self) -> Path:
        """通常Chromeの実行ファイルを設定値または標準配置から特定する。"""
        if settings.browser.executable_path is not None:
            path = Path(settings.browser.executable_path)
            if path.exists():
                return path
            raise FileNotFoundError(
                f"Chrome実行ファイルが見つかりません: {path}"
            )

        command = shutil.which("chrome") or shutil.which("chrome.exe")
        if command:
            return Path(command)

        candidates = [
            Path(os.environ.get("PROGRAMFILES", ""))
            / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("PROGRAMFILES(X86)", ""))
            / "Google/Chrome/Application/chrome.exe",
            Path(os.environ.get("LOCALAPPDATA", ""))
            / "Google/Chrome/Application/chrome.exe",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate

        raise FileNotFoundError(
            "Google Chromeが見つかりません。config.yamlの"
            "browser.executable_pathにchrome.exeのパスを設定してください。"
        )

    def run_manual_google_sign_in(self) -> None:
        """通常Chromeを専用プロファイルで起動し、認証完了を待つ。"""
        chrome_path = self.resolve_chrome_executable()
        user_data_dir = Path(settings.browser.user_data_dir)
        user_data_dir.mkdir(parents=True, exist_ok=True)
        logger.info(
            "通常Chromeを起動します。Google認証後、Chromeを閉じてください。"
        )
        creation_flags = (
            subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
        )
        process = subprocess.Popen(
            [
                str(chrome_path),
                f"--user-data-dir={user_data_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                settings.google.docs_url,
            ],
            close_fds=True,
            creationflags=creation_flags,
        )
        try:
            process.wait(
                timeout=settings.google.manual_sign_in_timeout_ms / 1_000
            )
        except subprocess.TimeoutExpired as exc:
            self.terminate_process_tree(process)
            raise TimeoutError(
                "Google手動認証がタイムアウトしました。"
                "Chromeを閉じて再実行してください。"
            ) from exc

    def terminate_process_tree(self, process: subprocess.Popen[bytes]) -> None:
        """手動認証用Chromeと子プロセスを確実に終了する。"""
        if process.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                check=False,
                capture_output=True,
                text=True,
            )
        else:
            process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)

    def show_google_sign_in_guidance(self) -> bool:
        """Google手動認証を開始することを利用者へ確認する。"""
        root = tk.Tk()
        root.withdraw()
        try:
            return messagebox.askokcancel(
                "Google認証が必要です",
                "Google Docsへのサインインが必要です。\n\n"
                "画面からGoogleへサインインし、docs.google.comが表示されたら、"
                "Chromeの全ウィンドウを閉じてください。",
                parent=root,
            )
        finally:
            root.destroy()

    async def check_google_authentication(
        self,
        playwright: Playwright,
    ) -> GoogleAuthenticationState:
        """一時的にChromeを起動しGoogle認証状態を確認する。"""
        context: BrowserContext | None = None
        try:
            context = await self.launch_chrome(playwright, headless=True)
            google_page = GoogleLoginPage(await self.get_page(context))
            await google_page.open()
            return await google_page.detect_authentication_state()
        finally:
            await self.close_context_safely(context)

    async def ensure_google_authenticated(self, playwright: Playwright) -> None:
        """未認証なら通常Chromeで手動認証し、認証状態を再確認する。"""
        state = await self.check_google_authentication(playwright)
        if state is GoogleAuthenticationState.SIGNED_IN:
            return
        if state is GoogleAuthenticationState.UNKNOWN:
            raise RuntimeError(
                "Googleの認証状態を判定できませんでした。"
                f" 設定URL={settings.google.docs_url}"
            )
        if not self.show_google_sign_in_guidance():
            raise RuntimeError("Google認証がキャンセルされました。")

        await asyncio.to_thread(self.run_manual_google_sign_in)
        verified_state = await self.check_google_authentication(playwright)
        if verified_state is not GoogleAuthenticationState.SIGNED_IN:
            raise RuntimeError(
                "Google認証後もGoogle Docsへのアクセスを確認できませんでした。"
            )

    async def prepare_authenticated_diggle_page(
        self,
        playwright: Playwright,
    ) -> tuple[BrowserContext, LoginPage]:
        """DIGGLE認証を確認し、認証済みの通常ページを返す。"""
        context = await self.launch_chrome(
            playwright,
            headless=settings.browser.headless,
        )
        login_page = LoginPage(await self.get_page(context))
        await login_page.open(settings.diggle.base_url)
        state = await login_page.detect_authentication_state()
        await self.close_context_safely(context)

        if state is AuthenticationState.SIGN_IN_REQUIRED:
            manual_context: BrowserContext | None = None
            try:
                manual_context = await self.launch_chrome(
                    playwright,
                    headless=False,
                )
                manual_login_page = LoginPage(
                    await self.get_page(manual_context)
                )
                await manual_login_page.open(settings.diggle.base_url)
                await manual_login_page.wait_for_manual_sign_in()
            finally:
                await self.close_context_safely(manual_context)
        elif state is not AuthenticationState.SIGNED_IN:
            raise RuntimeError("DIGGLEの認証状態を判定できませんでした。")

        normal_context = await self.launch_chrome(
            playwright,
            headless=settings.browser.headless,
        )
        normal_login_page = LoginPage(await self.get_page(normal_context))
        await normal_login_page.open(settings.diggle.base_url)
        final_state = await normal_login_page.detect_authentication_state()
        if final_state is not AuthenticationState.SIGNED_IN:
            await self.close_context_safely(normal_context)
            raise RuntimeError(
                "DIGGLEのサインイン済み状態を確認できませんでした。"
            )
        return normal_context, normal_login_page
