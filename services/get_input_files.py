"""共有フォルダから処理対象年月の入力ファイルを取得する。"""

import shutil
from datetime import date
from pathlib import Path

from config.config import BASE_DIR, settings
from core.logger import logger


def execute(target_month: date) -> None:
    """指定年月フォルダのファイルをinフォルダへコピーする。"""
    # TODO フォルダ名は最終的に"yyyy-MM"へ変更する
    folder_name = f"{target_month.year}年{target_month.month}月月次"
    src = Path.home() / settings.paths.shared_folder / folder_name
    dst = BASE_DIR / "in"

    logger.debug("処理対象年月: %s", target_month.strftime("%Y-%m"))
    logger.debug("コピー元: %s", src)
    logger.debug("コピー先: %s", dst)

    if not src.exists():
        raise FileNotFoundError(f"コピー元フォルダが存在しません: {src}")
    if not src.is_dir():
        raise NotADirectoryError(f"コピー元がフォルダではありません: {src}")

    dst.mkdir(parents=True, exist_ok=True)

    for file_path in dst.iterdir():
        if file_path.is_file():
            file_path.unlink()

    count = 0
    for file_path in src.iterdir():
        if file_path.is_file():
            shutil.copy2(file_path, dst / file_path.name)
            count += 1

    logger.info(
        "インプットデータコピー完了 対象年月=%s 件数=%s",
        target_month.strftime("%Y-%m"),
        count,
    )


if __name__ == "__main__":
    raise SystemExit(
        "このモジュールはmain.pyから処理対象年月を指定して実行してください。"
    )
