# `config/constants.py`

## 責務
月次処理、Excel/CSV変換、終了コードに関する固定値を管理する。

## 主な定数
- 対象年月: `%Y-%m`
- 入力Excel識別: `原価`
- 出力CSV識別: `100-2`
- Excel: `新02`, B4:AE
- 出力エンコーディング: `cp932`

## `ExitCode`
成功0、設定2、認証3、画面4、DL5、予期せぬエラー10。

## 依存/利用元
`main.py`, `services.put_kb_cos`。

## 留意点
`TARGET_MONTH_FORMAT` が同一値で重複定義されている。また `CSV_CONTENT_TYPES`, `DEFAULT_LOG_FORMAT` は収録ソースでは未使用。
