"""月次処理の分類と実行ステータスを定義する。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ProcessState(str, Enum):
    """処理分類ごとの状態。"""

    NOT_PROCESSED = "未処理"
    COMPLETED = "処理済"


class ProcessCategory(str, Enum):
    """選択可能な月次処理分類。定義順が画面表示・実行順となる。"""

    GET_INPUT_FILES = "get_input_files"
    DOWNLOAD_DIGGLE_CSV = "download_diggle_csv"
    CREATE_KB_COS = "create_kb_cos"

    @property
    def label(self) -> str:
        """画面とログに表示する日本語名を返す。"""
        labels = {
            ProcessCategory.GET_INPUT_FILES: "入力ファイル取得",
            ProcessCategory.DOWNLOAD_DIGGLE_CSV: "DIGGLE取込ファイル取得",
            ProcessCategory.CREATE_KB_COS: "100-2_売上原価ファイル作成",
        }
        return labels[self]


@dataclass(slots=True)
class ProcessStatus:
    """対象年月単位の処理分類別ステータス。"""

    target_month: str
    statuses: dict[ProcessCategory, ProcessState] = field(
        default_factory=lambda: {
            category: ProcessState.NOT_PROCESSED for category in ProcessCategory
        }
    )

    def get(self, category: ProcessCategory) -> ProcessState:
        """指定分類の状態を返す。"""
        return self.statuses.get(category, ProcessState.NOT_PROCESSED)

    def mark_completed(self, category: ProcessCategory) -> None:
        """指定分類を処理済へ変更する。"""
        self.statuses[category] = ProcessState.COMPLETED

    def to_dict(self) -> dict[str, Any]:
        """JSON保存可能な辞書へ変換する。"""
        return {
            "target_month": self.target_month,
            "processes": {
                category.value: {
                    "label": category.label,
                    "status": self.get(category).value,
                }
                for category in ProcessCategory
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], target_month: str) -> ProcessStatus:
        """JSON辞書から生成し、不足・不正な値は未処理として補完する。"""
        instance = cls(target_month=target_month)
        raw_processes = data.get("processes", {})
        if not isinstance(raw_processes, dict):
            return instance

        for category in ProcessCategory:
            raw_item = raw_processes.get(category.value, {})
            raw_status = raw_item.get("status") if isinstance(raw_item, dict) else None
            try:
                instance.statuses[category] = ProcessState(raw_status)
            except ValueError:
                instance.statuses[category] = ProcessState.NOT_PROCESSED
        return instance
