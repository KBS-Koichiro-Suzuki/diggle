"""Google Workspaceの認証状態を扱うPage Object。"""

from __future__ import annotations

from enum import Enum
from urllib.parse import urlparse

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from config.config import settings
from core.logger import logger


class GoogleAuthenticationState(Enum):
    """Googleの認証状態。"""

    SIGNED_IN = "signed_in"
    SIGN_IN_REQUIRED = "sign_in_required"
    UNKNOWN = "unknown"


class GoogleLoginPage:
    """Google Docsへのアクセス結果からGoogle認証状態を判定する。"""

    SIGN_IN_HOST = "accounts.google.com"
    DOCS_HOST = "docs.google.com"

    def __init__(self, page: Page) -> None:
        """操作対象ページを保持する。"""
        self.page = page

    async def open(self) -> None:
        """設定されたGoogle Docs URLを開く。"""
        logger.debug("Google Docsを開きます。url=%s", settings.google.docs_url)
        await self.page.goto(
            settings.google.docs_url,
            wait_until="domcontentloaded",
        )
        await self._wait_for_known_destination()
        logger.debug("Google Docs遷移後URL=%s", self.page.url)

    async def detect_authentication_state(self) -> GoogleAuthenticationState:
        """Google Docsへの遷移結果から認証状態を判定する。"""
        current_url = self.page.url

        if self._is_sign_in_url(current_url):
            logger.info("Googleへのサインインが必要です。")
            return GoogleAuthenticationState.SIGN_IN_REQUIRED

        if self._is_docs_url(current_url):
            if await self._has_account_indicator():
                logger.info("Google Docsのアカウント表示を確認しました。")
                return GoogleAuthenticationState.SIGNED_IN
            if await self._has_sign_in_control():
                logger.info("Google Docs上にサインイン導線を検出しました。")
                return GoogleAuthenticationState.SIGN_IN_REQUIRED

        logger.warning(
            "Googleの認証状態を判定できませんでした。current_url=%s",
            current_url,
        )
        return GoogleAuthenticationState.UNKNOWN

    async def _wait_for_known_destination(self) -> None:
        """Google Docsまたはサインイン画面への遷移を短時間待機する。"""
        try:
            await self.page.wait_for_url(
                lambda url: self._is_docs_url(url) or self._is_sign_in_url(url),
                timeout=settings.google.authentication_detection_timeout_ms,
                wait_until="domcontentloaded",
            )
        except PlaywrightTimeoutError:
            # goto完了時点ですでに最終URLの場合やGoogle側の画面変更に備え、
            # 現在URLによる判定へ処理を継続する。
            logger.debug(
                "Googleの既知URLへの遷移待機がタイムアウトしました。"
                "current_url=%s",
                self.page.url,
            )

    async def _has_account_indicator(self) -> bool:
        """Googleアカウントボタンが表示されているかを返す。"""
        locator = self.page.locator(
            "[aria-label*='Google アカウント'], "
            "[aria-label*='Google Account'], "
            "a[href*='myaccount.google.com']"
        ).first
        try:
            return await locator.is_visible(timeout=3_000)
        except PlaywrightTimeoutError:
            return False

    async def _has_sign_in_control(self) -> bool:
        """サインインリンクまたはボタンが表示されているかを返す。"""
        locator = self.page.locator(
            "a[href*='accounts.google.com/ServiceLogin'], "
            "a[href*='accounts.google.com/signin'], "
            "button:has-text('ログイン'), "
            "a:has-text('ログイン'), "
            "button:has-text('Sign in'), "
            "a:has-text('Sign in')"
        ).first
        try:
            return await locator.is_visible(timeout=3_000)
        except PlaywrightTimeoutError:
            return False

    @classmethod
    def _is_sign_in_url(cls, url: str) -> bool:
        """Googleサインイン画面かを返す。"""
        return urlparse(url).netloc.lower() == cls.SIGN_IN_HOST

    @classmethod
    def _is_docs_url(cls, url: str) -> bool:
        """Google Docs配下の画面かを返す。"""
        return urlparse(url).netloc.lower() == cls.DOCS_HOST
