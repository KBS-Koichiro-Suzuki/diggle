# `services/put_kb_cos.py`

## 責務
売上原価ExcelからDIGGLE取込用 `100-2` CSVを生成する。

## `execute(target_month)`
1. `paths.input` からファイル名に `原価` を含む `.xlsx/.xlsm` を1件選定。
2. `paths.output` から `100-2` を含む `.csv` を1件選定。
3. `excel.recalculate=true` の場合、Excel COMで完全再計算・保存。
4. `新02` シートの B4:AE最終行を計算済み値で読み込む。
5. 各行を `create_record()` でCSV行に変換。
6. 既存CSVのヘッダを保持し、データ部を置換。
7. ファイル名stem末尾2桁を対象月 `%m` へ置換。

## レコード変換
元データはB列始まりの30列。

- CSV先頭に `target_month.year` を追加。
- 配列index 26, 28, 29（Excel AB, AD, AE相当）は整数カンマ書式。
- index 27（AC相当）は整数カンマ書式 + ` JPY`。
- `None` は空文字。
- 数値は `Decimal` + `ROUND_HALF_UP` で整数へ丸める。

## ファイル選定 `_single_file()`
対象prefixを**含む**ファイル名かつ対象拡張子で、Excel一時ファイル `~$` を除外する。0件または複数件は `FileSelectionError`。

## 依存関係
`settings`, `config.constants`, `FileSelectionError`, `logger`, `csv_service`, `excel_service`。
