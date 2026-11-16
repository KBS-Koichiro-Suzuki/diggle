from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from config.config import settings
from config.constants import (
    END_COLUMN,
    INPUT_FILE_PREFIX,
    OUTPUT_ENCODING,
    OUTPUT_FILE_PREFIX,
    START_COLUMN,
    START_ROW,
    TARGET_SHEET_NAME,
)
from core.exceptions import FileSelectionError
from core.logger import logger
from services.csv_service import replace_records
from services.excel_service import read_values, recalculate_and_save

_NUMERIC_INDEXES = {26, 28, 29}  # B始まりの配列におけるAB、AD、AE
_JPY_INDEX = 27  # AC


def execute(target_month: date) -> Path:
    """売上原価ExcelからDIGGLE取込用CSVを作成する。"""

    input_path = _single_file(
        settings.paths.input,
        INPUT_FILE_PREFIX,
        {".xlsx", ".xlsm"},
    )

    output_path = _single_file(
        settings.paths.output,
        OUTPUT_FILE_PREFIX,
        {".csv"},
    )

    if settings.excel.recalculate:
        recalculate_and_save(
            input_path,
            visible=settings.excel.visible,
        )

    rows = read_values(
        input_path,
        TARGET_SHEET_NAME,
        START_ROW,
        START_COLUMN,
        END_COLUMN,
    )

    replace_records(
        output_path,
        (
            create_record(row, target_month)
            for row in rows
        ),
        encoding=OUTPUT_ENCODING,
    )

    result = _rename_for_month(
        output_path,
        target_month,
    )

    logger.info("売上原価CSV作成完了: %s", result)

    return result


def create_record(
    row: list[Any],
    target_month: date,
) -> list[str]:
    """CSVレコードを生成する。1列目に対象年を付与する。"""

    return [
        str(target_month.year),
        *format_record(row),
    ]


def format_record(row: list[Any]) -> list[str]:
    """AB、AC、AD、AE列を設計書の書式に変換する。"""

    result: list[str] = []

    for index, value in enumerate(row):
        if index in _NUMERIC_INDEXES:
            result.append(_integer(value))
        elif index == _JPY_INDEX:
            text = _integer(value)
            result.append(f"{text} JPY" if text else "")
        else:
            result.append("" if value is None else str(value))

    return result


def _integer(value: Any) -> str:
    """数値を#,##0形式へ変換する。"""

    if value is None or value == "":
        return ""

    try:
        number = Decimal(str(value)).quantize(
            Decimal(1),
            rounding=ROUND_HALF_UP,
        )
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(
            f"数値列に数値以外の値があります: {value}"
        ) from exc

    return f"{number:,.0f}"


def _single_file(
    directory: str | Path,
    prefix: str,
    suffixes: set[str],
) -> Path:
    """指定フォルダから対象ファイルを一意に取得する。"""

    directory_path = Path(directory)

    if not directory_path.exists():
        raise FileSelectionError(
            f"フォルダが見つかりません: {directory_path}"
        )

    files = sorted(
        path
        for path in directory_path.iterdir()
        if path.is_file()
        and prefix in path.name
        and path.suffix.lower() in suffixes
        and not path.name.startswith("~$")
    )

    if len(files) != 1:
        raise FileSelectionError(
            f"'{prefix}'を含む対象ファイルが1件必要です。"
            f"検出件数={len(files)} folder={directory_path}"
        )

    return files[0]


def _rename_for_month(
    path: Path,
    target_month: date,
) -> Path:
    """出力ファイル名末尾2桁を対象月へ変更する。"""

    if len(path.stem) < 2:
        raise ValueError(
            f"出力ファイル名が短すぎます: {path.name}"
        )

    destination = path.with_name(
        f"{path.stem[:-2]}{target_month:%m}{path.suffix}"
    )

    if destination != path:
        destination.unlink(missing_ok=True)
        path.replace(destination)

    return destination
