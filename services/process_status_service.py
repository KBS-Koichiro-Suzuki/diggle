"""対象年月ごとの処理ステータスをJSONで永続化する。"""

from __future__ import annotations

import json
from pathlib import Path

from config.process_status import ProcessStatus
from core.logger import logger


class ProcessStatusService:
    """logs/status配下の月次ステータスファイルを管理する。"""

    def __init__(self, status_dir: Path = Path("logs/status")) -> None:
        """保存先フォルダを設定する。"""
        self.status_dir = status_dir

    def load(self, target_month: str) -> ProcessStatus:
        """指定年月の状態を読み込む。存在しない場合は全分類を未処理とする。"""
        path = self._path_for(target_month)
        if not path.exists():
            return ProcessStatus(target_month=target_month)

        try:
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"処理ステータスを読み込めません: {path}") from exc

        if not isinstance(data, dict):
            raise RuntimeError(f"処理ステータスの形式が不正です: {path}")
        return ProcessStatus.from_dict(data, target_month)

    def save(self, status: ProcessStatus) -> Path:
        """状態を一時ファイル経由で安全に保存する。"""
        self.status_dir.mkdir(parents=True, exist_ok=True)
        path = self._path_for(status.target_month)
        temporary_path = path.with_suffix(".json.tmp")

        try:
            with temporary_path.open("w", encoding="utf-8", newline="\n") as file:
                json.dump(status.to_dict(), file, ensure_ascii=False, indent=2)
                file.write("\n")
            temporary_path.replace(path)
        except OSError as exc:
            temporary_path.unlink(missing_ok=True)
            raise RuntimeError(f"処理ステータスを保存できません: {path}") from exc

        logger.debug("処理ステータスを保存しました: %s", path)
        return path

    def load_or_create(self, target_month: str) -> ProcessStatus:
        """状態を読み込み、未作成の場合は初期JSONも作成する。"""
        status = self.load(target_month)
        path = self._path_for(target_month)
        if not path.exists():
            self.save(status)
        return status

    def _path_for(self, target_month: str) -> Path:
        """指定年月のJSONパスを返す。"""
        return self.status_dir / f"{target_month}.json"
