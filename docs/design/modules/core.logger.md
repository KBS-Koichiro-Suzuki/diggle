# `core/logger.py`

## 責務
アプリケーション共通logger `diggle` を初期化し、ファイルとコンソールへ出力する。

## 処理
- `settings.logging.path` を作成。
- `Asia/Tokyo` の日付で `diggle_YYYYMMDD.log` を決定。
- 設定ログレベルを適用。
- UTF-8 FileHandlerとStreamHandlerを登録。

## 依存関係
`config.config.settings`, `logging`, `zoneinfo`。

## 留意点
モジュール再読込等で複数回import処理が走る環境ではhandlerの重複追加を防ぐガードはない。
