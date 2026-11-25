"""バックログ単位の月次処理を定義するワークフローモジュール。"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from config.constants import TARGET_MONTH_FORMAT
from config.process_status import ProcessCategory
from core.logger import logger
from pages.achievement_data_source_page import AchievementDataSourcePage
from pages.login_page import LoginPage
from services import get_input_files, put_kb_cos
from services.process_status_service import ProcessStatusService


@dataclass(frozen=True, slots=True)
class BacklogDefinition:
    """バックログ番号と既存の処理分類の対応を表す。"""

    number: int
    category: ProcessCategory
    feature_name: str
    status_managed: bool
    mark_completed_on_success: bool

    @property
    def display_name(self) -> str:
        """ログ表示用に番号を含む名称を返す。"""
        return f"No.{self.number} {self.feature_name}"


@dataclass(frozen=True, slots=True)
class BacklogExecutionContext:
    """各バックログ処理へ渡す実行時情報。"""

    target_month: date
    login_page: LoginPage


BACKLOG_DEFINITIONS: tuple[BacklogDefinition, ...] = (
    BacklogDefinition(
        number=2,
        category=ProcessCategory.GET_INPUT_FILES,
        feature_name="準備ファイル読込",
        status_managed=False,
        mark_completed_on_success=False,
    ),
    BacklogDefinition(
        number=3,
        category=ProcessCategory.DOWNLOAD_DIGGLE_CSV,
        feature_name="取込ファイル一括ダウンロード",
        status_managed=True,
        mark_completed_on_success=True,
    ),
    BacklogDefinition(
        number=6,
        category=ProcessCategory.CREATE_KB_COS,
        feature_name="売上原価取込（100-2）",
        status_managed=True,
        # 現在は put_kb_cos によるファイル作成部分のみのため、
        # No.6全体の処理済にはしない。
        mark_completed_on_success=False,
    ),
)


class BacklogWorkflow(ABC):
    """バックログ単位の処理が実装する共通インターフェース。"""

    definition: BacklogDefinition

    @abstractmethod
    async def execute(self, context: BacklogExecutionContext) -> None:
        """対象月のバックログ処理を実行する。"""


class PrepareFilesWorkflow(BacklogWorkflow):
    """No.2 準備ファイル読込を実行する。"""

    definition = BACKLOG_DEFINITIONS[0]

    async def execute(self, context: BacklogExecutionContext) -> None:
        """SPO同期フォルダの入力ファイルを処理フォルダへコピーする。"""
        await asyncio.to_thread(get_input_files.execute, context.target_month)


class DownloadDiggleCsvWorkflow(BacklogWorkflow):
    """No.3 取込ファイル一括ダウンロードを実行する。"""

    definition = BACKLOG_DEFINITIONS[1]

    async def execute(self, context: BacklogExecutionContext) -> None:
        """DIGGLEから更新対象の元CSVを一括取得する。"""
        data_source_page = AchievementDataSourcePage(context.login_page.page)
        saved_files = await data_source_page.download_latest_csv_files(
            save_dir="./data"
        )
        for saved_file in saved_files:
            logger.info("ダウンロード完了: %s", saved_file)


class CreateKbCostOfSalesWorkflow(BacklogWorkflow):
    """No.6 売上原価取込のうち既存実装済み部分を実行する。"""

    definition = BACKLOG_DEFINITIONS[2]

    async def execute(self, context: BacklogExecutionContext) -> None:
        """既存サービスを使い売上原価の取込用データを作成する。"""
        await asyncio.to_thread(put_kb_cos.execute, context.target_month)


class BacklogWorkflowRunner:
    """選択されたバックログを番号順に実行し、状態を保存する。"""

    def __init__(self, status_service: ProcessStatusService) -> None:
        """ステータスサービスを受け取って初期化する。"""
        self._status_service = status_service

    async def run(
        self,
        context: BacklogExecutionContext,
        selected_categories: tuple[ProcessCategory, ...],
    ) -> None:
        """必須処理と選択済み処理を実行し、完了時に状態更新する。"""
        selected = set(selected_categories)
        workflows = tuple(
            workflow
            for workflow in build_implemented_backlog_workflows()
            if not workflow.definition.status_managed
            or workflow.definition.category in selected
        )

        managed_workflows = tuple(
            workflow for workflow in workflows if workflow.definition.status_managed
        )
        process_status = None
        if managed_workflows:
            target_month_text = context.target_month.strftime(TARGET_MONTH_FORMAT)
            process_status = self._status_service.load_or_create(target_month_text)

        for workflow in workflows:
            definition = workflow.definition
            logger.info("処理開始: %s", definition.display_name)
            try:
                await workflow.execute(context)
            except Exception:  # noqa: BLE001
                logger.exception("処理失敗: %s", definition.display_name)
                raise

            logger.info("処理成功: %s", definition.display_name)
            if not definition.status_managed:
                logger.debug(
                    "ステータス管理対象外のため状態更新を省略します: %s",
                    definition.display_name,
                )
                continue

            if not definition.mark_completed_on_success:
                logger.info(
                    "一部実装のため処理済へ更新しません: %s",
                    definition.display_name,
                )
                continue

            if process_status is None:
                raise RuntimeError("ステータス情報が初期化されていません。")
            process_status.mark_completed(definition.category)
            self._status_service.save(process_status)
            logger.info("処理済へ更新しました: %s", definition.display_name)


def build_implemented_backlog_workflows() -> tuple[BacklogWorkflow, ...]:
    """現在実装済みのバックログワークフローを番号順で返す。"""
    workflows: tuple[BacklogWorkflow, ...] = (
        PrepareFilesWorkflow(),
        DownloadDiggleCsvWorkflow(),
        CreateKbCostOfSalesWorkflow(),
    )
    return tuple(sorted(workflows, key=lambda workflow: workflow.definition.number))
