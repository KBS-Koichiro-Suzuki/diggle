from playwright.sync_api import (
    Error as PlaywrightError,
)
from playwright.sync_api import (
    sync_playwright,
)

from config.config import settings
from core.logger import logger
from pages.account_page import AccountPage
from pages.achievement_data_source_page import (
    AchievementDataSourcePage,
)
from pages.login_page import LoginPage
from services import get_input_files


def main() -> None:

    # SPOのファイルを作業フォルダへコピー
    # get_input_files.execute()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=settings.diggle.headless,
        )

        context = browser.new_context(
            accept_downloads=True,
        )

        page = context.new_page()
        logged_in = False

        try:
            login_page = LoginPage(page)

            login_page.login(
                url=settings.diggle.base_url,
                user_id=settings.diggle.user,
                password=settings.diggle.password.get_secret_value(),
            )

            logged_in = True
            logger.info("DIGGLEへのログインが完了しました。")

            # data_source_page = AchievementDataSourcePage(page)

            # saved_files = data_source_page.download_latest_csv_files(save_dir="./data")

            # logger.debug(f"CSVダウンロード完了: {len(saved_files)}件")

            # for saved_file in saved_files:
            #     logger.debug(f"  {saved_file.resolve()}")

        except PlaywrightError as exc:
            logger.error(f"Playwright処理でエラーが発生しました: {exc}")
            raise

        except Exception as exc:
            logger.error(f"処理中にエラーが発生しました: {exc}")
            raise

        finally:
            if logged_in:
                try:
                    account_page = AccountPage(page)
                    account_page.logout()
                except PlaywrightError as logout_error:
                    logger.error(f"[WARNING] ログアウトに失敗しました: {logout_error}")

            context.close()
            browser.close()


if __name__ == "__main__":
    main()
