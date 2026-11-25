# `services/process_status_service.py`

## 責務
対象年月単位の処理ステータスを `logs/status/<yyyy-MM>.json` へ永続化する。

## 処理
- `load()`: 存在しなければ全未処理を返す。JSON破損はRuntimeError。
- `save()`: `.json.tmp` にUTF-8/indent=2で保存後 `replace()`。
- `load_or_create()`: 初回は初期JSONまで作成。
- `_path_for()`: 年月から保存パスを生成。

## 依存関係
`config.process_status.ProcessStatus`, `logger`, `json`。

## 利用元
`main.py` のGUIおよび業務完了状態更新。
