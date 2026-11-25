# DIGGLE自動化ツール 設定仕様書

## 1. 設定管理方針

設定は `config/config.py` の `Settings` に集約され、以下の優先順位で統合される。

1. `Settings(...)` 初期値
2. OS環境変数
3. `.env`
4. `config.yaml`
5. モデルに定義されたデフォルト値

環境変数/.envでは `env_nested_delimiter="__"` を使用するため、例として `browser.headless` は `BROWSER__HEADLESS` で上書きできる。

設定モデルは `frozen=True` で、起動後の変更を禁止する。未知項目は、子モデルでは `extra="forbid"`、ルートSettingsでは `extra="ignore"` の設定となっている。

## 2. 設定ファイル

### 2.1 config.yaml

現行値は以下のとおり。

| セクション | 項目 | 現行値 | 型/用途 |
|---|---|---:|---|
| diggle | `base_url` | `https://kirin-kb.diggle.jp` | DIGGLE開始URL |
| diggle | `timeout_ms` | `30000` | 通常操作タイムアウト(ms) |
| diggle | `navigation_timeout_ms` | `60000` | 画面遷移タイムアウト(ms) |
| diggle | `authentication_detection_timeout_ms` | `30000` | DIGGLE認証判定(ms) |
| diggle | `manual_sign_in_timeout_ms` | `600000` | DIGGLE手動認証待機(ms) |
| google | `docs_url` | `https://docs.google.com/` | Google認証確認URL |
| google | `authentication_detection_timeout_ms` | `30000` | Google認証判定(ms) |
| google | `manual_sign_in_timeout_ms` | `600000` | Google手動認証待機(ms) |
| browser | `channel` | `chrome` | Playwright起動チャネル |
| browser | `headless` | `true` | 通常処理のヘッドレス設定 |
| browser | `executable_path` | `null` | Chrome実行ファイル明示指定 |
| browser | `user_data_dir` | `user_data` | 自動化専用Chromeプロファイル |
| browser | `slow_mo_ms` | `0` | Playwright操作遅延(ms) |
| excel | `visible` | `false` | COM再計算時のExcel表示 |
| excel | `recalculate` | `false` | CSV生成前のExcel再計算実施 |
| logging | `path` | `logs` | ログ出力先 |
| logging | `level` | `INFO` | ログレベル |
| paths | `input` | `in` | 売上原価Excel検索先 |
| paths | `output` | `data` | 100-2 CSV検索・出力先 |

### 2.2 .env / OS環境変数

ソース一覧に `.env` 実体は含まれていない。実装上、YAML項目は二重アンダースコア形式で上書きできる。

例:

```env
BROWSER__HEADLESS=false
BROWSER__EXECUTABLE_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe
PATHS__SHARED_FOLDER=<共有フォルダの相対パス>
LOGGING__LEVEL=DEBUG
EXCEL__RECALCULATE=true
```

特に `get_input_files.execute()` は `settings.paths.shared_folder` を利用するため、`config.yaml` に未定義の `shared_folder` は `.env` 等で設定する必要がある。

## 3. Pydantic設定モデル

### 3.1 DiggleConfig

| 項目 | 必須 | デフォルト | 参照箇所 |
|---|---|---:|---|
| `base_url` | Yes | なし | `main.prepare_authenticated_diggle_page` |
| `timeout_ms` | No | 30000 | BrowserContext、Page Object |
| `navigation_timeout_ms` | No | 60000 | BrowserContext |
| `authentication_detection_timeout_ms` | No | 30000 | `LoginPage` |
| `manual_sign_in_timeout_ms` | No | 600000 | `LoginPage` |
| `file_timeout_ms` | No | 60000 | 現行ソースでは未参照 |

### 3.2 GoogleConfig

`docs_url` は `https://docs.google.com/` で始まることをvalidatorで検証する。

| 項目 | デフォルト | 参照箇所 |
|---|---:|---|
| `docs_url` | `https://docs.google.com/` | Google認証確認、通常Chrome起動 |
| `authentication_detection_timeout_ms` | 30000 | `GoogleLoginPage` |
| `manual_sign_in_timeout_ms` | 600000 | 手動Chromeのprocess.wait |

### 3.3 BrowserConfig

`executable_path` と `user_data_dir` は相対パスの場合、プロジェクトルート基準の絶対パスへ変換される。

### 3.4 LoggingConfig

- `path` はプロジェクトルート基準で絶対化。
- `level` は入力時に大文字へ正規化。
- 許可値は `DEBUG`, `INFO`, `WARNING`, `ERROR`。

### 3.5 ExcelConfig

- `visible`: COM操作時のExcelウィンドウ表示有無。
- `recalculate`: `put_kb_cos.execute()` のExcel完全再計算を制御。
- モデル既定値は `recalculate=True` だが、現行 `config.yaml` は `false` のため、通常は再計算しない。

### 3.6 PathsConfig

| 項目 | 用途 |
|---|---|
| `input` | 売上原価Excelの検索フォルダ |
| `output` | 100-2の元CSVおよび生成CSVのフォルダ |
| `shared_folder` | 月次入力ファイル取得元。`Path.home()` 配下として扱う |

## 4. 固定値 (`config/constants.py`)

| 定数 | 値 | 用途 |
|---|---|---|
| `TARGET_MONTH_FORMAT` | `%Y-%m` | GUI/状態ファイルの対象年月 |
| `INPUT_FILE_PREFIX` | `原価` | 入力Excelのファイル選択 |
| `OUTPUT_FILE_PREFIX` | `100-2` | 出力CSVのファイル選択 |
| `TARGET_SHEET_NAME` | `新02` | Excel読込対象シート |
| `START_ROW` | `4` | 読込開始行 |
| `START_COLUMN` | `2` | B列 |
| `END_COLUMN` | `31` | AE列 |
| `OUTPUT_ENCODING` | `cp932` | 出力CSV文字コード |
| `CSV_CONTENT_TYPES` | CSV関連MIME 4種 | 現行ソースでは未参照 |
| `DEFAULT_LOG_FORMAT` | logging書式 | 現行 `core.logger` では未参照 |

`TARGET_MONTH_FORMAT` はファイル内で2回定義されている。値は同一のため実行結果への影響はないが、重複定義として整理対象である。

## 5. 終了コード

`ExitCode` は以下を定義する。

| コード | 名称 | 意味 |
|---:|---|---|
| 0 | `SUCCESS` | 正常終了 |
| 2 | `CONFIGURATION_ERROR` | 設定エラー |
| 3 | `AUTHENTICATION_ERROR` | 認証エラー |
| 4 | `PAGE_OPERATION_ERROR` | Playwright/画面操作エラー |
| 5 | `DOWNLOAD_ERROR` | ダウンロードエラー |
| 10 | `UNEXPECTED_ERROR` | その他例外 |

現行 `async_main()` は `PlaywrightError` を4、それ以外を10へ変換する。2, 3, 5は定義されているが、現状の上位例外ハンドリングでは個別返却されていない。

## 6. 処理ステータス管理項目

`ProcessCategory`:

| 値 | 表示名 |
|---|---|
| `get_input_files` | 入力ファイル取得 |
| `download_diggle_csv` | DIGGLE取込ファイル取得 |
| `create_kb_cos` | 100-2_売上原価ファイル作成 |

`ProcessState`:

- `未処理`
- `処理済`

状態ファイル例:

```json
{
  "target_month": "2026-10",
  "processes": {
    "get_input_files": {"label": "入力ファイル取得", "status": "処理済"},
    "download_diggle_csv": {"label": "DIGGLE取込ファイル取得", "status": "未処理"},
    "create_kb_cos": {"label": "100-2_売上原価ファイル作成", "status": "未処理"}
  }
}
```

## 7. ログ管理

`core/logger.py` は起動時に `settings.logging.path` を作成し、日本時間の日付で以下へ出力する。

```text
logs/diggle_YYYYMMDD.log
```

ログ書式:

```text
YYYY-MM-DD hh:mm:ss,mmm [LEVEL] message
```

同じloggerへファイルハンドラとコンソールハンドラを登録する。

## 8. 設定上の注意事項

- `shared_folder` は `Path.home() / shared_folder / <年月フォルダ>` として解決される。
- `config.yaml` には `shared_folder` がないため、入力ファイル取得を使用する環境では別途設定が必要。
- `BASE_DIR` は通常 `config/config.py` の2階層上、PyInstaller等で `sys.frozen=True` の場合は実行ファイル配置先となる。
- `browser.user_data_dir` はGoogleとDIGGLEで共用されるため、同一プロファイルを複数Chromeプロセスから同時利用しない設計になっている。
