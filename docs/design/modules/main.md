# `main.py`

## 責務
アプリケーションの実行入口。対象年月/処理分類GUI、Chrome起動、Google・DIGGLE認証準備、月次処理の順序制御、終了コード制御を担当する。

## 主要な型・関数

### `ExecutionSelection`
対象年月 `target_month` と選択された `ProcessCategory` のタプルを保持する不変dataclass。

### `previous_month(base_date)`
基準日の前月末日を返す。GUIのデフォルト対象年月算出に使用。

### `parse_target_month(value)`
`yyyy-MM` を月初日の `date` に変換する。ゼロ埋め形式も検証する。

### `select_execution_targets(status_service)`
Tkinter GUIを表示する。対象月変更時に状態JSONを読み込み、未処理分類へ自動チェックする。実行ボタンで `ExecutionSelection` を返す。

### `launch_chrome(playwright, headless=...)`
Playwrightの `launch_persistent_context()` でChrome本体を専用 `user_data_dir` とともに起動する。ダウンロード許可、slow_mo、既定timeoutを設定する。

### `resolve_chrome_executable()`
設定値、PATH、Windows標準配置の順にChrome実行ファイルを探索する。

### `ensure_google_authenticated(playwright)`
Google Docsへのアクセスで認証状態を確認する。未認証時は通常Chromeを別プロセス起動し、手動認証後に再検証する。

### `prepare_authenticated_diggle_page(playwright)`
DIGGLE認証を確認し、未認証なら表示Chromeで手動サインインを待機する。その後、通常設定で新しいContextを起動し再確認する。

### `run_automation(login_page, selection, status_service)`
選択された3処理を定義順に実行し、各処理成功直後に状態JSONを `処理済` へ更新する。

### `async_main(...)`
Playwrightライフサイクルを管理し、認証準備→業務処理を実行する。Playwright例外は終了コード4、その他は10。

### `main()`
同期側エントリポイント。GUI選択後 `asyncio.run()` を起動する。

## 依存関係
- `config.config.settings`
- `config.constants.ExitCode`, `TARGET_MONTH_FORMAT`
- `config.process_status.ProcessCategory`, `ProcessState`
- `core.logger.logger`
- `pages.AchievementDataSourcePage`, `GoogleLoginPage`, `LoginPage`
- `services.get_input_files`, `put_kb_cos`, `ProcessStatusService`
- `playwright.async_api`
- `tkinter`

## 呼び出し先
`main` → GUI/状態管理 → Google認証 → DIGGLE認証 → 各サービス/Page Object。

## 留意点
現行では本来 `workflows` に置ける業務順序・認証フローまで `main.py` が保持しており、責務は大きい。
