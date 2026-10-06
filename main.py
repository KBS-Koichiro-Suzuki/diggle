"""DIGGLE自動操作の実行入口"""
from __future__ import annotations

import asyncio
from pathlib import Path

from playwright.async_api import (
    BrowserContext,
    Playwright,
    async_playwright,
)
from playwright.async_api import (
    Error as PlaywrightError,
)

from config.config import settings
from config.constants import ExitCode
from core.logger import logger
from pages.achievement_data_source_page import AchievementDataSourcePage
from pages.login_page import AuthenticationState, LoginPage
from services import get_input_files


async def launch_chrome(
    playwright: Playwright,
    *,
    headless: bool,
) -> BrowserContext:
    """専用の永続プロファイルでインストール済みChromeを起動する。"""
    user_data_dir = Path(settings.browser.user_data_dir)
    user_data_dir.mkdir(parents=True, exist_ok=True)

    launch_options: dict[str, object] = {
        "user_data_dir": str(user_data_dir),
        "headless": headless,
        "accept_downloads": True,
        "slow_mo": settings.browser.slow_mo_ms,
    }

    if settings.browser.executable_path is not None:
        launch_options["executable_path"] = str(
            settings.browser.executable_path,
        )
    else:
        launch_options["channel"] = settings.browser.channel

    context = await playwright.chromium.launch_persistent_context(
        **launch_options,
    )
    context.set_default_timeout(settings.diggle.timeout_ms)
    context.set_default_navigation_timeout(
        settings.diggle.navigation_timeout_ms,
    )
    return context


async def close_context_safely(
    context: BrowserContext | None,
) -> None:
    """未終了のBrowserContextを閉じ、終了済みの場合は何もしない。"""
    if context is None:
        return

    try:
        pages = context.pages
        if pages is None:
            return
        await context.close()
    except PlaywrightError as exc:
        # ユーザーがChromeを閉じた場合や、ブラウザー側ですでに終了した場合は
        # TargetClosedErrorになる。終了処理では元の例外を上書きしない。
        logger.debug(
            "BrowserContextはすでに終了しています: %s",
            exc,
        )


async def open_diggle(context: BrowserContext) -> LoginPage:
    """開始URLを開き、DIGGLEのPage Objectを返す。"""
    page = context.pages[0] if context.pages else await context.new_page()
    login_page = LoginPage(page)
    await login_page.open(settings.diggle.base_url)
    return login_page


async def run_automation(login_page: LoginPage) -> None:
    """認証後の既存自動操作を実行する。"""
    logger.info("サインイン済みです。自動操作を開始します。")

    # 共有フォルダから対象ファイルを処理フォルダへコピー
    get_input_files.execute()

    # 元ファイルダウンロード
    data_source_page = AchievementDataSourcePage(login_page.page)
    saved_files = await data_source_page.download_latest_csv_files(save_dir="./data",)
    for saved_file in saved_files:
        logger.info("ダウンロード完了: %s", saved_file)    


async def async_main() -> int:
    """認証状態を確認し、表示Chromeで自動操作を実行する。"""
    context: BrowserContext | None = None

    try:
        async with async_playwright() as playwright:
            # headlessで保存済みセッションの有効性を確認する。
            context = await launch_chrome(playwright, headless=True)
            login_page = await open_diggle(context)
            state = await login_page.detect_authentication_state()

            # close中に例外が発生してもfinallyで二重closeしないよう、
            # 先にcontextの参照を外してから終了する。
            context_to_close = context
            context = None
            await close_context_safely(context_to_close)

            # 通常時および手動サインイン時は表示Chromeを使用する。
            context = await launch_chrome(playwright, headless=False)
            login_page = await open_diggle(context)

            if state is AuthenticationState.SIGN_IN_REQUIRED:
                logger.info(
                    "未認証です。表示されたChromeでサインインしてください。",
                )
                await login_page.wait_for_manual_sign_in()
            elif state is not AuthenticationState.SIGNED_IN:
                raise RuntimeError(
                    "DIGGLEの認証状態を判定できませんでした。"
                    f" current_url={login_page.page.url}",
                )

            current_state = await login_page.detect_authentication_state()
            if current_state is not AuthenticationState.SIGNED_IN:
                raise RuntimeError(
                    "サインイン後も/dashboardへの遷移を確認できませんでした。",
                )

            await run_automation(login_page)
            return int(ExitCode.SUCCESS)

    except PlaywrightError as exc:
        logger.error(
            "Playwright処理でエラーが発生しました: %s",
            exc,
        )
        return int(ExitCode.PAGE_OPERATION_ERROR)
    except Exception as exc:  # noqa: BLE001
        logger.error("処理中にエラーが発生しました: %s", exc)
        return int(ExitCode.UNEXPECTED_ERROR)
    finally:
        context_to_close = context
        context = None
        await close_context_safely(context_to_close)


def main() -> int:
    """非同期のメイン処理を開始し、終了コードを返す。"""
    return asyncio.run(async_main())


if __name__ == "__main__":
    raise SystemExit(main())
