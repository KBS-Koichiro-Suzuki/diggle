from playwright.sync_api import Page

from config.config import settings
from core.logger import logger


class AccountPage:

    def __init__(self, page: Page):
        self.page = page

    def logout(self) -> None:

        # アカウントメニューを開く
        self.page.get_by_text(
            "アカウント"
        ).click()

        # React描画待ち
        self.page.get_by_text(
            "ログアウト"
        ).wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms
        )

        # ログアウト
        self.page.get_by_text(
            "ログアウト"
        ).click()

        # ログイン画面表示確認
        self.page.locator(
            'input[value="ログイン"]'
        ).wait_for(
            state="visible",
            timeout=settings.diggle.timeout_ms
        )

        logger.debug("ログアウト完了")