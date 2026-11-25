# `services/excel_service.py`

## 責務
Excel本体による再計算と、openpyxlによる計算済み値の読込を提供する。

## `recalculate_and_save(path, visible=False)`
- `pythoncom.CoInitialize()`。
- `DispatchEx("Excel.Application")` で独立Excelを起動。
- UpdateLinks=0, ReadOnly=Falseで開く。
- `CalculateFullRebuild()` → `Save()`。
- finallyでWorkbook close、Excel Quit、GC、`CoUninitialize()`。

## `read_values(...)`
- `load_workbook(data_only=True, read_only=True)`。
- 対象シート存在確認。
- `max_row` から逆走してB:AE等指定範囲に値がある最終行を検出。
- 指定開始行から最終行まで値配列として返却。

## 利用元
`services.put_kb_cos`。

## 留意点
COM処理のためWindows + Microsoft Excelが必要。`data_only=True` は保存済み計算結果を読むため、再計算を無効化する場合は利用者保存時点のキャッシュ値に依存する。
