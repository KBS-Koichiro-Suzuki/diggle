"""DIGGLE自動操作のメインモジュール。"""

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

from playwright.async_api import BrowserContext, Page, Playwright, async_playwright
from playwright.async_api import Error as PlaywrightError

from config.config import settings
from config.constants import TARGET_MONTH_FORMAT, ExitCode
from config.process_status import ProcessCategory, ProcessState
from core.logger import logger
from pages.achievement_data_source_page import AchievementDataSourcePage
from pages.google_login_page import GoogleAuthenticationState, GoogleLoginPage
from pages.login_page import AuthenticationState, LoginPage
from services import get_input_files, put_kb_cos
from services.process_status_service import ProcessStatusService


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


def select_execution_targets(
    status_service: ProcessStatusService,
) -> ExecutionSelection | None:
    """対象年月、現在状態、実行する処理分類をGUIで選択する。"""
    root = tk.Tk()
    root.title("処理対象年月・処理分類の指定")
    root.resizable(False, False)
    result: ExecutionSelection | None = None
    month_value = tk.StringVar(
        value=previous_month(date.today()).strftime(TARGET_MONTH_FORMAT)
    )
    check_values = {
        category: tk.BooleanVar(value=True) for category in ProcessCategory
    }
    status_labels: dict[ProcessCategory, ttk.Label] = {}
    loaded_month: date | None = None

    frame = ttk.Frame(root, padding=16)
    frame.grid(row=0, column=0, sticky="nsew")
    ttk.Label(frame, text="処理対象年月（yyyy-MM）").grid(
        row=0, column=0, columnspan=2, sticky="w"
    )
    month_entry = ttk.Entry(frame, textvariable=month_value, width=14)
    month_entry.grid(row=1, column=0, sticky="w", pady=(4, 12))
    process_frame = ttk.LabelFrame(frame, text="処理分類", padding=10)
    process_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
    ttk.Label(process_frame, text="実行").grid(row=0, column=0, padx=(0, 10))
    ttk.Label(process_frame, text="処理分類").grid(row=0, column=1, sticky="w")
    ttk.Label(process_frame, text="現在の状態").grid(row=0, column=2, padx=(24, 0))

    for row_index, category in enumerate(ProcessCategory, start=1):
        ttk.Checkbutton(process_frame, variable=check_values[category]).grid(
            row=row_index, column=0
        )
        ttk.Label(process_frame, text=category.label).grid(
            row=row_index, column=1, sticky="w", pady=4
        )
        label = ttk.Label(process_frame, text=ProcessState.NOT_PROCESSED.value)
        label.grid(row=row_index, column=2, padx=(24, 0), sticky="w")
        status_labels[category] = label

    def load_status(*_args: object) -> bool:
        """入力年月の状態を読み込み、表示と初期チェックを更新する。"""
        nonlocal loaded_month
        try:
            target_month = parse_target_month(month_value.get())
            target_month_text = target_month.strftime(TARGET_MONTH_FORMAT)
            process_status = status_service.load_or_create(target_month_text)
        except ValueError:
            return False
        except RuntimeError as exc:
            messagebox.showerror("ステータス読込エラー", str(exc), parent=root)
            return False
        loaded_month = target_month
        for category in ProcessCategory:
            state = process_status.get(category)
            status_labels[category].configure(text=state.value)
            check_values[category].set(state is ProcessState.NOT_PROCESSED)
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
            category for category in ProcessCategory if check_values[category].get()
        )
        if not selected and not messagebox.askyesno(
            "実行対象なし",
            "実行対象が選択されていません。処理を終了しますか？",
            parent=root,
        ):
            return
        result = ExecutionSelection(target_month, selected)
        root.destroy()

    ttk.Button(frame, text="ステータス再読込", command=load_status).grid(
        row=1, column=1, sticky="e", pady=(4, 12)
    )
    button_frame = ttk.Frame(frame)
    button_frame.grid(row=3, column=0, columnspan=2, sticky="e", pady=(14, 0))
    ttk.Button(button_frame, text="キャンセル", command=root.destroy).grid(
        row=0, column=0, padx=(0, 8)
    )
    ttk.Button(button_frame, text="実行", command=submit).grid(row=0, column=1)
    month_entry.bind("<FocusOut>", load_status)
    month_entry.bind("<Return>", load_status)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    load_status()
    month_entry.focus_set()
    root.mainloop()
    return result


async def launch_chrome(
    playwright: Playwright,
    *,
    headless: bool,
) -> BrowserContext:
    """専用永続プロファイルでChrome本体をPlaywright制御下に起動する。"""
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
        launch_options["executable_path"] = str(settings.browser.executable_path)
    context = await playwright.chromium.launch_persistent_context(**launch_options)
    context.set_default_timeout(settings.diggle.timeout_ms)
    context.set_default_navigation_timeout(settings.diggle.navigation_timeout_ms)
    return context


async def close_context_safely(context: BrowserContext | None) -> None:
    """BrowserContextを安全に閉じる。"""
    if context is None:
        return
    try:
        await context.close()
    except PlaywrightError as exc:
        logger.debug("BrowserContextはすでに終了しています: %s", exc)


async def get_page(context: BrowserContext) -> Page:
    """先頭ページ、または新規ページを返す。"""
    return context.pages[0] if context.pages else await context.new_page()


def resolve_chrome_executable() -> Path:
    """通常Chromeの実行ファイルを設定値または標準配置から特定する。"""
    if settings.browser.executable_path is not None:
        path = Path(settings.browser.executable_path)
        if path.exists():
            return path
        raise FileNotFoundError(f"Chrome実行ファイルが見つかりません: {path}")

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


def run_manual_google_sign_in() -> None:
    """通常Chromeを専用プロファイルで起動し、利用者の認証完了を待つ。"""
    chrome_path = resolve_chrome_executable()
    user_data_dir = Path(settings.browser.user_data_dir)
    user_data_dir.mkdir(parents=True, exist_ok=True)

    logger.info(
        "通常Chromeを起動します。Google認証後、Chromeの全ウィンドウを閉じてください。"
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
    )
    try:
        process.wait(timeout=settings.google.manual_sign_in_timeout_ms / 1_000)
    except subprocess.TimeoutExpired as exc:
        process.terminate()
        raise TimeoutError(
            "Google手動認証がタイムアウトしました。Chromeを閉じて再実行してください。"
        ) from exc


def show_google_sign_in_guidance() -> bool:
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
    playwright: Playwright,
) -> GoogleAuthenticationState:
    """一時的にPlaywright Chromeを起動しGoogle認証状態を確認する。"""
    context: BrowserContext | None = None
    try:
        context = await launch_chrome(playwright, headless=True)
        google_page = GoogleLoginPage(await get_page(context))
        await google_page.open()
        return await google_page.detect_authentication_state()
    finally:
        await close_context_safely(context)


async def ensure_google_authenticated(playwright: Playwright) -> None:
    """Google認証を確認し、未認証なら通常Chromeで手動認証後に再確認する。"""
    state = await check_google_authentication(playwright)
    if state is GoogleAuthenticationState.SIGNED_IN:
        return
    if state is GoogleAuthenticationState.UNKNOWN:
        raise RuntimeError(
            "Googleの認証状態を判定できませんでした。"
            f" 設定URL={settings.google.docs_url}"
        )
    if not show_google_sign_in_guidance():
        raise RuntimeError("Google認証がキャンセルされました。")

    # PlaywrightのContextはcheck_google_authentication内ですでに閉じてあるため、
    # 同じuser_data_dirを通常Chromeから安全に使用できる。
    await asyncio.to_thread(run_manual_google_sign_in)

    verified_state = await check_google_authentication(playwright)
    if verified_state is not GoogleAuthenticationState.SIGNED_IN:
        raise RuntimeError(
            "Google認証後もGoogle Docsへのアクセスを確認できませんでした。"
        )


async def prepare_authenticated_diggle_page(
    playwright: Playwright,
) -> tuple[BrowserContext, LoginPage]:
    """DIGGLE認証を確認し、認証済みの通常ページを返す。"""
    context = await launch_chrome(playwright, headless=settings.browser.headless)
    login_page = LoginPage(await get_page(context))
    await login_page.open(settings.diggle.base_url)
    state = await login_page.detect_authentication_state()
    await close_context_safely(context)

    if state is AuthenticationState.SIGN_IN_REQUIRED:
        manual_context: BrowserContext | None = None
        try:
            manual_context = await launch_chrome(playwright, headless=False)
            manual_login_page = LoginPage(await get_page(manual_context))
            await manual_login_page.open(settings.diggle.base_url)
            await manual_login_page.wait_for_manual_sign_in()
        finally:
            await close_context_safely(manual_context)
    elif state is not AuthenticationState.SIGNED_IN:
        raise RuntimeError("DIGGLEの認証状態を判定できませんでした。")

    normal_context = await launch_chrome(
        playwright,
        headless=settings.browser.headless,
    )
    normal_login_page = LoginPage(await get_page(normal_context))
    await normal_login_page.open(settings.diggle.base_url)
    final_state = await normal_login_page.detect_authentication_state()
    if final_state is not AuthenticationState.SIGNED_IN:
        await close_context_safely(normal_context)
        raise RuntimeError("DIGGLEのサインイン済み状態を確認できませんでした。")
    return normal_context, normal_login_page


async def run_automation(
    login_page: LoginPage,
    selection: ExecutionSelection,
    status_service: ProcessStatusService,
) -> None:
    """選択された処理だけを定義順に実行し、成功時に状態を保存する。"""
    target_month = selection.target_month
    target_month_text = target_month.strftime(TARGET_MONTH_FORMAT)
    process_status = status_service.load_or_create(target_month_text)
    selected = set(selection.selected_categories)

    async def mark_completed(category: ProcessCategory) -> None:
        """完了状態を即時保存する。"""
        process_status.mark_completed(category)
        status_service.save(process_status)
        logger.info("処理済へ更新しました: %s", category.label)

    if ProcessCategory.GET_INPUT_FILES in selected:
        logger.info("処理開始: %s", ProcessCategory.GET_INPUT_FILES.label)
        get_input_files.execute(target_month)
        await mark_completed(ProcessCategory.GET_INPUT_FILES)

    if ProcessCategory.DOWNLOAD_DIGGLE_CSV in selected:
        logger.info("処理開始: %s", ProcessCategory.DOWNLOAD_DIGGLE_CSV.label)
        data_source_page = AchievementDataSourcePage(login_page.page)
        saved_files = await data_source_page.download_latest_csv_files(
            save_dir="./data"
        )
        for saved_file in saved_files:
            logger.info("ダウンロード完了: %s", saved_file)
        await mark_completed(ProcessCategory.DOWNLOAD_DIGGLE_CSV)

    if ProcessCategory.CREATE_KB_COS in selected:
        logger.info("処理開始: %s", ProcessCategory.CREATE_KB_COS.label)
        put_kb_cos.execute(target_month)
        await mark_completed(ProcessCategory.CREATE_KB_COS)


async def async_main(
    selection: ExecutionSelection,
    status_service: ProcessStatusService,
) -> int:
    """Google・DIGGLE認証を準備し、選択処理を実行する。"""
    context: BrowserContext | None = None
    try:
        async with async_playwright() as playwright:
            await ensure_google_authenticated(playwright)
            context, login_page = await prepare_authenticated_diggle_page(playwright)
            await run_automation(login_page, selection, status_service)
            return int(ExitCode.SUCCESS)
    except PlaywrightError as exc:
        logger.exception("Playwright処理でエラーが発生しました: %s", exc)
        return int(ExitCode.PAGE_OPERATION_ERROR)
    except Exception as exc:  # noqa: BLE001
        logger.exception("処理中にエラーが発生しました: %s", exc)
        return int(ExitCode.UNEXPECTED_ERROR)
    finally:
        await close_context_safely(context)


def main() -> int:
    """処理選択画面を表示し、選択された月次処理を実行する。"""
    try:
        status_service = ProcessStatusService()
        selection = select_execution_targets(status_service)
        if selection is None or not selection.selected_categories:
            logger.info("実行対象がないため終了します。")
            return int(ExitCode.SUCCESS)
        return asyncio.run(async_main(selection, status_service))
    except KeyboardInterrupt:
        logger.warning("ユーザー操作により処理が中断されました。")
        return int(ExitCode.UNEXPECTED_ERROR)
    except Exception:
        logger.exception("メイン処理で予期しないエラーが発生しました。")
        return int(ExitCode.UNEXPECTED_ERROR)


if __name__ == "__main__":
    raise SystemExit(main())
