"""DIGGLE自動操作のメインモジュール"""

from __future__ import annotations

import asyncio
import tkinter as tk
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import messagebox, simpledialog

from playwright.async_api import BrowserContext, Playwright, async_playwright
from playwright.async_api import Error as PlaywrightError

from config.config import settings
from config.constants import TARGET_MONTH_FORMAT, ExitCode
from core.logger import logger
from pages.achievement_data_source_page import AchievementDataSourcePage
from pages.login_page import AuthenticationState, LoginPage
from services import get_input_files, put_kb_cos


def previous_month(base_date: date) -> date:
    """基準日の前月1日を返す。"""
    return base_date.replace(day=1) - timedelta(days=1)


def select_target_month() -> date | None:
    """GUIで処理対象年月を受け付け、対象月の1日を返す。"""
    default_value = previous_month(date.today()).strftime(TARGET_MONTH_FORMAT)
    root = tk.Tk()
    root.withdraw()

    try:
        while True:
            value = simpledialog.askstring(
                title="処理対象年月の指定",
                prompt="処理対象年月を yyyy-MM 形式で入力してください。",
                initialvalue=default_value,
                parent=root,
            )
            if value is None:
                return None

            normalized_value = value.strip()
            try:
                target_month = datetime.strptime(
                    normalized_value,
                    TARGET_MONTH_FORMAT,
                ).date()
            except ValueError:
                messagebox.showerror(
                    title="入力エラー",
                    message="yyyy-MM形式で正しい年月を入力してください。\n例: 2026-09",
                    parent=root,
                )
                continue

            if target_month.strftime(TARGET_MONTH_FORMAT) != normalized_value:
                messagebox.showerror(
                    title="入力エラー",
                    message="年月はゼロ埋めしたyyyy-MM形式で入力してください。\n例: 2026-09",
                    parent=root,
                )
                continue

            return target_month.replace(day=1)
    finally:
        root.destroy()


async def launch_chrome(
    playwright: Playwright,
    *,
    headless: bool,
) -> BrowserContext:
    """専用の永続プロファイルでChromeを起動する。"""
    user_data_dir = Path(settings.browser.user_data_dir)
    user_data_dir.mkdir(parents=True, exist_ok=True)
    launch_options: dict[str, object] = {
        "user_data_dir": str(user_data_dir),
        "headless": headless,
        "accept_downloads": True,
        "slow_mo": settings.browser.slow_mo_ms,
    }

    context = await playwright.chromium.launch_persistent_context(**launch_options)
    context.set_default_timeout(settings.diggle.timeout_ms)
    context.set_default_navigation_timeout(settings.diggle.navigation_timeout_ms)
    return context


async def close_context_safely(context: BrowserContext | None) -> None:
    """未終了のBrowserContextを閉じ、終了済みの場合は何もしない。"""
    if context is None:
        return
    try:
        await context.close()
    except PlaywrightError as exc:
        logger.debug("BrowserContextはすでに終了しています: %s", exc)


async def open_diggle(context: BrowserContext) -> LoginPage:
    """開始URLを開き、DIGGLEのLoginPageを返す。"""
    page = context.pages[0] if context.pages else await context.new_page()
    login_page = LoginPage(page)
    await login_page.open(settings.diggle.base_url)
    return login_page


async def start_normal_mode(
    playwright: Playwright,
) -> tuple[BrowserContext, LoginPage]:
    """環境設定のheadless値に従って通常モードを起動する。"""
    context = await launch_chrome(playwright, headless=settings.diggle.headless)
    login_page = await open_diggle(context)
    return context, login_page


async def sign_in_manually(playwright: Playwright) -> None:
    """表示Chromeを起動し、ユーザーによる手動認証を待機する。"""
    context: BrowserContext | None = None
    try:
        logger.info("未認証です。表示されたChromeでサインインしてください。")
        context = await launch_chrome(playwright, headless=False)
        login_page = await open_diggle(context)
        await login_page.wait_for_manual_sign_in()
        state = await login_page.detect_authentication_state()
        if state is not AuthenticationState.SIGNED_IN:
            raise RuntimeError(
                "サインイン後も/dashboardへの遷移を確認できませんでした。"
            )
        logger.info("サインインが完了しました。")
    finally:
        await close_context_safely(context)


async def prepare_authenticated_page(
    playwright: Playwright,
) -> tuple[BrowserContext, LoginPage]:
    """必要に応じて認証し、通常モードの認証済みページを返す。"""
    context, login_page = await start_normal_mode(playwright)
    try:
        state = await login_page.detect_authentication_state()
        if state is AuthenticationState.SIGNED_IN:
            return context, login_page
        if state is not AuthenticationState.SIGN_IN_REQUIRED:
            raise RuntimeError(
                "DIGGLEの認証状態を判定できませんでした。"
                f" current_url={login_page.page.url}"
            )

        await close_context_safely(context)
        context = None
        await sign_in_manually(playwright)
        context, login_page = await start_normal_mode(playwright)
        state = await login_page.detect_authentication_state()
        if state is not AuthenticationState.SIGNED_IN:
            raise RuntimeError(
                "認証後の通常モード再起動で、"
                "サインイン済み状態を確認できませんでした。"
                f" current_url={login_page.page.url}"
            )
        return context, login_page
    except Exception:
        await close_context_safely(context)
        raise


async def run_automation(login_page: LoginPage, target_month: date) -> None:
    """処理対象年月を各処理へ渡し、認証後の自動操作を実行する。"""
    target_month_text = target_month.strftime(TARGET_MONTH_FORMAT)
    logger.info("処理対象年月=%s", target_month_text)
    logger.info("サインイン済みです。自動操作を開始します。")

    # SPOの同期フォルダから作業フォルダへファイルをコピー
    get_input_files.execute(target_month)

    data_source_page = AchievementDataSourcePage(login_page.page)

    # 取込ファイルダウンロード
    saved_files = await data_source_page.download_latest_csv_files(save_dir="./data")
    for saved_file in saved_files:
        logger.info("ダウンロード完了: %s", saved_file)

    # 100-2_売上原価ファイル作成
    put_kb_cos.execute(target_month)

async def async_main(target_month: date) -> int:
    """認証済みの通常モードを準備し、自動操作を実行する。"""
    context: BrowserContext | None = None
    try:
        async with async_playwright() as playwright:
            context, login_page = await prepare_authenticated_page(playwright)
            await run_automation(login_page, target_month)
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
    """GUIで対象年月を取得し、非同期のメイン処理を安全に実行する。"""
    try:
        target_month = select_target_month()
        if target_month is None:
            logger.info("処理対象年月の指定がキャンセルされたため終了します。")
            return int(ExitCode.SUCCESS)

        return asyncio.run(async_main(target_month))
    except KeyboardInterrupt:
        logger.warning("ユーザー操作により処理が中断されました。")
        return int(ExitCode.UNEXPECTED_ERROR)
    except Exception:
        logger.exception(
            "メイン処理で予期しないエラーが発生しました。安全に終了します。"
        )
        return int(ExitCode.UNEXPECTED_ERROR)


if __name__ == "__main__":
    raise SystemExit(main())
