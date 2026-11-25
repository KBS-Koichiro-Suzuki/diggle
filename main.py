"""DIGGLE月次自動処理の実行入口。"""

from __future__ import annotations

from multiprocessing import freeze_support

from config.constants import ExitCode
from core.execution_status_window import execution_status
from core.logger import logger
from workflows import DiggleMonthlyWorkflow


def main() -> int:
    """DIGGLE月次業務ワークフローを起動し、終了コードを返す。"""
    execution_status.attach_logger(logger)

    try:
        workflow = DiggleMonthlyWorkflow()
        exit_code = int(workflow.run())

        if execution_status.is_started:
            if exit_code == 0:
                execution_status.complete("処理が正常に完了しました。")
            else:
                execution_status.fail(
                    "エラーが発生しました。ログを確認してください。"
                )

        return exit_code
    except KeyboardInterrupt:
        logger.warning("ユーザー操作により処理が中断されました。")
        execution_status.fail("エラーが発生しました。ログを確認してください。")
        return int(ExitCode.UNEXPECTED_ERROR)
    except Exception:  # noqa: BLE001
        logger.exception("メイン処理で予期しないエラーが発生しました。")
        execution_status.fail(
            "エラーが発生しました。ログを確認してください。"
        )
        return int(ExitCode.UNEXPECTED_ERROR)
    finally:
        execution_status.detach_logger(logger)


if __name__ == "__main__":
    freeze_support()
    raise SystemExit(main())
