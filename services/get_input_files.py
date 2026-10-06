import shutil
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from config.config import BASE_DIR, settings
from core.logger import logger


def execute() -> None:
    """前月フォルダのファイルを in フォルダへコピー"""

    tokyo_now = datetime.now(ZoneInfo("Asia/Tokyo"))

    last_month = (
        tokyo_now.replace(day=1)
        - timedelta(days=1)
    )

    folder_name = (
        f"{last_month.year}年"
        f"{last_month.month}月月次"
    )

    src = (
        Path.home()
        / settings.paths.shared_folder
        / folder_name
    )

    dst = BASE_DIR / "in"

    logger.debug(f"コピー元: {src}")
    logger.debug(f"コピー先: {dst}")

    if not src.exists():
        raise FileNotFoundError(
            f"コピー元フォルダが存在しません: {src}"
        )

    dst.mkdir(
        parents=True,
        exist_ok=True
    )

    # 古いファイル削除
    for f in dst.iterdir():
        if f.is_file():
            f.unlink()

    count = 0

    # コピー
    for f in src.iterdir():
        if f.is_file():
            shutil.copy2(
                f,
                dst / f.name
            )
            count += 1

    logger.info(
        f"インプットデータコピー完了 件数={count}"
    )


if __name__ == "__main__":
    execute()