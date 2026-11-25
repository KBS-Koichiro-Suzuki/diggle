"""DIGGLE月次自動処理の実行入口。"""

from __future__ import annotations

from config.constants import ExitCode
from core.logger import logger
from workflows import DiggleMonthlyWorkflow


def main() -> int:
    """DIGGLE月次業務ワークフローを起動し、終了コードを返す。"""
    try:
        workflow = DiggleMonthlyWorkflow()
        return workflow.run()
    except KeyboardInterrupt:
        logger.warning("ユーザー操作により処理が中断されました。")
        return int(ExitCode.UNEXPECTED_ERROR)
    except Exception:  # noqa: BLE001
        logger.exception("メイン処理で予期しないエラーが発生しました。")
        return int(ExitCode.UNEXPECTED_ERROR)


if __name__ == "__main__":
    raise SystemExit(main())
