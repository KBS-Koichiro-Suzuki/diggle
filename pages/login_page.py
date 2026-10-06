"""DIGGLEの認証状態を扱うPage Object。"""
from __future__ import annotations

from enum import Enum
from urllib.parse import urlparse

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from config.config import settings
from core.logger import logger


class AuthenticationState(Enum):
    """DIGGLEの認証状態。"""

    SIGNED_IN = "signed_in"
    SIGN_IN_REQUIRED = "sign_in_required"
    UNKNOWN = "unknown"


class LoginPage:
    """DIGGLEへの接続、認証判定、手動サインイン待機を担当する。"""

    def __init__(self, page: Page) -> None:
        """操作対象のPlaywrightページを保持する。"""
        self.page = page

    async def open(self, url: str) -> None:
        """DIGGLEの開始URLを開く。"""
        logger.debug("DIGGLE開始URLへ接続します。")
        await self.page.goto(url, wait_until="domcontentloaded")

    async def detect_authentication_state(self) -> AuthenticationState:
        """遷移先URLから現在の認証状態を判定する。"""
        try:
            await self.page.wait_for_url(
                lambda url: self._is_dashboard_url(url)
                or self._is_sign_in_url(url),
                timeout=settings.diggle.authentication_detection_timeout_ms,
                wait_until="domcontentloaded",
            )
        except PlaywrightTimeoutError:
            logger.warning(
                "認証状態の判定がタイムアウトしました。current_url=%s",
                self.page.url,
            )
            return AuthenticationState.UNKNOWN

        if self._is_dashboard_url(self.page.url):
            return AuthenticationState.SIGNED_IN
        if self._is_sign_in_url(self.page.url):
            return AuthenticationState.SIGN_IN_REQUIRED
        return AuthenticationState.UNKNOWN

    async def wait_for_manual_sign_in(self) -> None:
        """実行者のサインイン後、dashboardへ遷移するまで待機する。"""
        logger.info("表示されたChromeでDIGGLEにサインインしてください。")
        await self.page.wait_for_url(
            self._is_dashboard_url,
            timeout=settings.diggle.manual_sign_in_timeout_ms,
            wait_until="domcontentloaded",
        )
        logger.info("DIGGLEへのサインインを検知しました。")

    @staticmethod
    def _is_dashboard_url(url: str) -> bool:
        """URLがdashboardまたはその配下かを返す。"""
        path = urlparse(url).path.rstrip("/")
        return path == "/dashboard" or path.startswith("/dashboard/")

    @staticmethod
    def _is_sign_in_url(url: str) -> bool:
        """URLがDIGGLEのサインイン画面かを返す。"""
        parsed_url = urlparse(url)
        return (
            parsed_url.netloc == "app.diggle.jp"
            and parsed_url.path.rstrip("/") == "/users/sign_in"
        )
