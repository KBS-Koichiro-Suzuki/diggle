# `services/csv_service.py`

## 責務
既存CSVの1行目をヘッダとして保持し、2行目以降を新規レコードで置換する。

## `replace_records(path, records, encoding)`
1. 指定encodingで既存CSVを読み、先頭行を取得。
2. ヘッダなしなら `ValueError`。
3. `<suffix>.tmp` へヘッダとrecordsを書込。
4. 改行はCRLF、quoteは最小限。
5. `temporary.replace(path)` で置換。
6. finallyで一時ファイルを削除。

## 利用元
`services.put_kb_cos`。
