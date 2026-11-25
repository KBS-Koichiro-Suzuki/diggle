# `config/process_status.py`

## 責務
月次処理分類、処理状態、対象年月単位の状態データモデルを定義する。

## 型
- `ProcessState`: `未処理`, `処理済`
- `ProcessCategory`: 入力ファイル取得、DIGGLE取込ファイル取得、100-2売上原価ファイル作成
- `ProcessStatus`: `target_month` と分類別状態dictを保持

## 処理
`to_dict()` でJSON保存形式へ変換。`from_dict()` は不足・不正ステータスを安全側の `未処理` として復元する。

## 依存/利用元
`main.py`, `services.process_status_service`。
