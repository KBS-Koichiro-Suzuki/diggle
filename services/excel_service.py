from __future__ import annotations

import gc
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from core.logger import logger


def recalculate_and_save(path: Path, *, visible: bool = False) -> None:
    """Excel本体でブックを完全再計算して保存する。"""
    import pythoncom
    import win32com.client

    excel = None
    workbook = None
    pythoncom.CoInitialize()
    try:
        excel = win32com.client.DispatchEx("Excel.Application")
        excel.Visible = visible
        excel.DisplayAlerts = False
        workbook = excel.Workbooks.Open(str(path.resolve()), UpdateLinks=0, ReadOnly=False)
        excel.CalculateFullRebuild()
        workbook.Save()
        logger.debug("Excel再計算完了: %s", path.name)
    finally:
        if workbook is not None:
            workbook.Close(SaveChanges=False)
        if excel is not None:
            excel.Quit()
        del workbook, excel
        gc.collect()
        pythoncom.CoUninitialize()


def read_values(path: Path, sheet_name: str, start_row: int, start_column: int, end_column: int) -> list[list[Any]]:
    """指定範囲を、数式の計算済み値として読み込む。"""
    workbook = load_workbook(path, data_only=True, read_only=True)
    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"対象シートがありません: {sheet_name}")
        sheet = workbook[sheet_name]
        last_row = start_row - 1
        for row_no in range(sheet.max_row, start_row - 1, -1):
            if any(sheet.cell(row_no, col).value is not None for col in range(start_column, end_column + 1)):
                last_row = row_no
                break
        if last_row < start_row:
            return []
        return [list(row) for row in sheet.iter_rows(min_row=start_row, max_row=last_row, min_col=start_column, max_col=end_column, values_only=True)]
    finally:
        workbook.close()
