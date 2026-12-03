"""DIGGLE月次業務の全体順序を制御するワークフローモジュール。"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from playwright.async_api import (
    BrowserContext,
    async_playwright,
)
from playwright.async_api import (
    Error as PlaywrightError,
)

from config.config import settings
from config.constants import ExitCode
from core.logger import logger
from services.process_status_service import ProcessStatusService
from workflows.backlog_workflows import (
    BacklogExecutionContext,
    BacklogWorkflowRunner,
)
from workflows.startup_workflow import ExecutionSelection, StartupWorkflow


class DiggleMonthlyWorkflow:
    """起動処理と選択されたバックログ処理を組み合わせて実行する。"""

    def __init__(self) -> None:
        """共有するステータスサービスと子ワークフローを初期化する。"""
        self._status_service = ProcessStatusService()
        self._startup_workflow = StartupWorkflow(self._status_service)
        self._backlog_runner = BacklogWorkflowRunner(self._status_service)
        self._lock_file: Path | None = None

    def run(self) -> int:
        """多重起動を防止し、実行対象を選択して月次処理を開始する。"""
        try:
            self._acquire_execution_lock()
            selection = self._startup_workflow.select_execution_targets()
            if selection is None:
                logger.info("ユーザー操作によりDIGGLE月次業務を終了します。")
                return int(ExitCode.SUCCESS)
            return asyncio.run(self._run_async(selection))
        except RuntimeError as exc:
            logger.error("起動できません: %s", exc)
            return int(ExitCode.UNEXPECTED_ERROR)
        finally:
            self._release_execution_lock()

    def _acquire_execution_lock(self) -> None:
        """共有Chromeプロファイルを使用するアプリの多重起動を禁止する。"""
        user_data_dir = Path(settings.browser.user_data_dir)
        user_data_dir.mkdir(parents=True, exist_ok=True)
        lock_file = user_data_dir / ".diggle_automation.lock"
        try:
            file_descriptor = os.open(
                lock_file,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            )
        except FileExistsError as exc:
            raise RuntimeError(
                "DIGGLE月次業務はすでに起動しています。"
                "先に起動した画面またはChromeを終了してから再実行してください。"
            ) from exc
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as lock:
            lock.write(str(os.getpid()))
        self._lock_file = lock_file

    def _release_execution_lock(self) -> None:
        """自プロセスが作成した多重起動防止ロックを解除する。"""
        if self._lock_file is None:
            return
        try:
            self._lock_file.unlink(missing_ok=True)
        finally:
            self._lock_file = None

    async def _run_async(self, selection: ExecutionSelection) -> int:
        """認証後、選択バックログを番号順に実行する。"""
        context: BrowserContext | None = None
        try:
            async with async_playwright() as playwright:
                await self._startup_workflow.ensure_google_authenticated(playwright)
                context, login_page = (
                    await self._startup_workflow.prepare_authenticated_diggle_page(
                        playwright
                    )
                )
                execution_context = BacklogExecutionContext(
                    target_month=selection.target_month,
                    login_page=login_page,
                )
                await self._backlog_runner.run(
                    execution_context,
                    selection.selected_categories,
                )
                return int(ExitCode.SUCCESS)
        except PlaywrightError as exc:
            logger.exception("Playwright処理でエラーが発生しました: %s", exc)
            return int(ExitCode.PAGE_OPERATION_ERROR)
        except Exception as exc:  # noqa: BLE001
            logger.exception("処理中にエラーが発生しました: %s", exc)
            return int(ExitCode.UNEXPECTED_ERROR)
        finally:
            await self._startup_workflow.close_context_safely(context)
