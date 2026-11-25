# `config/config.py`

## 責務
`config.yaml`、`.env`、OS環境変数をPydantic Settingsで統合し、型検証済みのグローバル `settings` を提供する。

## 処理
- `_app_dir()`: 通常時はプロジェクトルート、frozen実行時はexe配置先を返す。
- `_abs()`: 相対Pathを `BASE_DIR` 基準で絶対化。
- `Frozen`: 子設定モデルの共通基底。変更不可、未知項目禁止。
- `DiggleConfig`, `GoogleConfig`, `BrowserConfig`, `LoggingConfig`, `ExcelConfig`, `PathsConfig`: セクション別設定モデル。
- `Settings.settings_customise_sources()`: 初期値→OS環境変数→dotenv→YAMLの優先順位を定義。
- `get_settings()`: `config.yaml` の存在確認後に設定を生成。`lru_cache(1)` で単一化。

## 依存関係
`pydantic`, `pydantic-settings`, `pathlib`, `sys`。

## 利用元
ほぼ全モジュール。特に `core.logger` がimport時に設定を参照するため、設定不備は起動初期に顕在化する。
