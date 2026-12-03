# 機能設計書：起動処理
_FUNC_001_

## 1. 文書概要

### 1.1 目的

本書は、DIGGLE月次業務自動化プログラムの起動時に実行される以下の処理仕様を、既存Pythonソースから復元して定義する。

1. 対象年月の初期設定
2. 実行対象処理の選択
3. 月次処理ステータスの表示
4. 実行状況ウィンドウの起動
5. Google認証状態の確認
6. Google手動認証
7. DIGGLE認証状態の確認
8. DIGGLE手動サインイン
9. 後続処理へ渡す認証済みブラウザーの準備
10. ブラウザーコンテキストの安全な終了

### 1.2 対象範囲

- 対象年月の入力・検証
- 対象年月別ステータスJSONの読み込み・新規作成
- ステータス管理対象処理の一覧表示と初期選択
- 実行対象処理の確定
- 実行状況ウィンドウの起動
- 自動化専用Chromeプロファイルの準備
- GoogleおよびDIGGLEの認証状態確認
- 未認証時の手動認証
- 認証済みDIGGLEページの返却
- ブラウザーコンテキストの終了

### 1.3 対象外

- No.2以降の個別バックログ処理
- DIGGLEからのCSVダウンロード
- Excel・CSV加工
- DIGGLEへのファイル登録
- 各バックログ完了後のステータス更新
- アカウント、パスワード、MFA情報の自動入力
- GoogleまたはDIGGLEのアカウント発行
- Chrome本体のインストール

### 1.4 前提条件

- 実行入口は`src/main.py`とする。
- Python 3.14およびPlaywright非同期APIを使用する。
- Playwright内包ChromiumではなくChrome本体を使用する。
- GoogleとDIGGLEは同じ自動化専用Chromeプロファイルを共用する。
- `config.yaml`がアプリケーションリソースディレクトリに存在する。
- GUI表示が可能なWindowsデスクトップ環境である。
- 手動認証時に利用者がChromeを操作できる。

## 2. 参照情報

### 2.1 参照ソース

| ファイル | 確認内容 |
|---|---|
| `src/workflows/startup_workflow.py` | 起動処理本体 |
| `src/workflows/diggle_monthly_workflow.py` | 起動処理の呼出順序、後続処理との接続 |
| `src/workflows/backlog_workflows.py` | GUIに表示するバックログ定義 |
| `src/main.py` | 実行入口、終了通知 |
| `src/pages/google_login_page.py` | Google認証判定 |
| `src/pages/login_page.py` | DIGGLE認証判定、手動サインイン待機 |
| `src/services/process_status_service.py` | 月次ステータスの読み書き |
| `src/config/process_status.py` | 処理分類、状態、JSON形式 |
| `src/config/config.py` | 設定モデル、設定値の優先順位 |
| `src/config/constants.py` | 対象年月書式、終了コード |
| `src/core/execution_status_window.py` | 実行状況ウィンドウ |
| `src/core/logger.py` | ログ出力方式 |
| `src/config.yaml` | 非機密設定値 |

### 2.2 復元方針

- 実装済みの動作を現行仕様として記載する。
- ソースから確認できない運用要件は推測で補完しない。
- 実装上の懸念は仕様と分けて「残存課題・リスク」に記載する。
- ナレッジ上で`.txt`として格納されたファイルは対応する`.py`として読み替える。

## 3. 機能概要

### 3.1 機能説明

起動処理はTkinterの対象選択画面を表示し、利用者が対象年月と処理対象を確定すると、別プロセスで実行状況ウィンドウを起動する。その後Playwrightを開始し、Google認証、DIGGLE認証の順に認証状態を確認する。

未認証の場合は画面表示ありのChromeを起動し、利用者による手動認証を待つ。最終的にDIGGLEへサインイン済みであることを再確認し、認証済みの`BrowserContext`と`LoginPage`を後続処理へ引き渡す。

### 3.2 入力

| 入力 | 形式 | 必須 | 初期値・取得元 |
|---|---|---:|---|
| 対象年月 | `YYYY-MM` | 必須 | 実行日の前月 |
| 実行対象処理 | 複数選択 | 任意 | 未処理の項目を選択 |
| 月次処理ステータス | JSON | 自動 | `logs/status/YYYY-MM.json` |
| DIGGLE URL | URL | 必須 | `settings.diggle.base_url` |
| Google Docs URL | URL | 必須 | `settings.google.docs_url` |
| Chromeプロファイル | パス | 必須 | `settings.browser.user_data_dir` |
| Chrome実行ファイル | パス | 条件付き | 設定値または標準配置から探索 |

### 3.3 出力

| 出力 | 内容 | 使用先 |
|---|---|---|
| `ExecutionSelection` | 対象年月、選択された処理分類 | `DiggleMonthlyWorkflow` |
| `BrowserContext` | DIGGLE認証済み永続コンテキスト | 後続バックログ処理 |
| `LoginPage` | 認証済みDIGGLEページ | 後続バックログ処理 |
| ステータスJSON | 対象年月の初期ステータス | 対象選択画面、後続処理 |
| 実行状況ウィンドウ | 実行中・完了・エラー表示 | 利用者 |

### 3.4 完了条件

- 利用者が対象年月と実行対象を確定している。
- Google認証状態が`SIGNED_IN`である。
- DIGGLE認証状態が`SIGNED_IN`である。
- 後続処理用の`BrowserContext`が有効である。
- `LoginPage`がDIGGLE認証済みページを保持している。

利用者が対象選択画面をキャンセルした場合は正常終了とし、後続処理を実行しない。

## 4. 処理フロー

1. `main.py`を起動する。
2. 実行状況通知用ログハンドラーを接続する。
3. `DiggleMonthlyWorkflow`を生成する。
4. `StartupWorkflow`と`ProcessStatusService`を初期化する。
5. 対象選択画面を表示する。
6. 前月を対象年月の初期値として設定する。
7. ステータス管理対象バックログを一覧表示する。
8. 対象年月のステータスJSONを読み込む。存在しない場合は新規作成する。
9. 未処理項目を選択状態、処理済項目を未選択状態にする。
10. 利用者が対象年月と実行対象を確定する。
11. 実行状況ウィンドウを別プロセスで起動する。
12. Playwrightを開始する。
13. Google認証を確認する。
14. 必要に応じてGoogle手動認証を実行し、再確認する。
15. DIGGLE認証を確認する。
16. 必要に応じてDIGGLE手動サインインを実行する。
17. 通常設定でChromeを再起動する。
18. DIGGLE認証済みであることを最終確認する。
19. 認証済みコンテキストとページを後続処理へ渡す。
20. 後続処理終了後、ブラウザーコンテキストを閉じる。

### 4.1 分岐条件

#### 対象選択

| 条件 | 処理 |
|---|---|
| キャンセルまたはウィンドウを閉じる | `None`を返し正常終了 |
| 年月形式が不正 | エラーダイアログを表示し入力欄へフォーカス |
| 年月変更後に実行 | 変更年月のステータスを再読込 |
| ステータス読込失敗 | エラーダイアログを表示し確定しない |

#### Google認証

| 判定 | 処理 |
|---|---|
| `SIGNED_IN` | 次の処理へ進む |
| `SIGN_IN_REQUIRED` | 案内ダイアログを表示し手動認証 |
| `UNKNOWN` | `RuntimeError`で停止 |
| 案内をキャンセル | `RuntimeError`で停止 |
| 手動認証後も未認証 | `RuntimeError`で停止 |

#### DIGGLE認証

| 判定 | 処理 |
|---|---|
| `SIGNED_IN` | 後続処理用コンテキストを再生成 |
| `SIGN_IN_REQUIRED` | 画面表示ありChromeで手動サインイン |
| `UNKNOWN` | `RuntimeError`で停止 |
| 最終確認が`SIGNED_IN`以外 | コンテキストを閉じて停止 |

## 5. 詳細処理仕様

### 5.1 対象年月

- 初期値は実行日の前月とする。
- 入力値の前後空白を除去する。
- `datetime.strptime()`と`TARGET_MONTH_FORMAT`で解析する。
- 再フォーマット結果と入力値が一致することを確認し、ゼロ埋めした`YYYY-MM`形式を強制する。
- 内部では対象月1日の`date`として保持する。

### 5.2 対象処理選択

- `BACKLOG_DEFINITIONS`から`status_managed=True`の定義を抽出する。
- バックログ番号順に表示する。
- 「未処理」は初期選択する。
- 「処理済」は初期選択しない。
- 処理済項目の手動再選択は禁止しない。

### 5.3 Google認証

1. ヘッドレスChromeでGoogle Docs URLを開く。
2. `docs.google.com`または`accounts.google.com`への遷移を待つ。
3. URLと画面要素から認証状態を判定する。
4. 未認証の場合は案内ダイアログを表示する。
5. 利用者が続行した場合、通常Chromeを専用プロファイル付きで起動する。
6. 利用者が認証後にChromeを閉じるまで待つ。
7. 再度ヘッドレスChromeを起動して認証状態を確認する。

### 5.4 DIGGLE認証

1. DIGGLEルートURLを開く。
2. `/dashboard`配下またはサインイン画面への遷移を待つ。
3. 未認証の場合、画面表示ありChromeを起動する。
4. `/dashboard`配下へ遷移するまで利用者の手動サインインを待つ。
5. 手動認証用コンテキストを閉じる。
6. 通常設定でChromeを再起動する。
7. DIGGLEルートURLを開き、認証済み状態を最終確認する。

### 5.5 Chrome実行ファイル探索順

1. `settings.browser.executable_path`
2. `PATH`上の`chrome`または`chrome.exe`
3. `%PROGRAMFILES%/Google/Chrome/Application/chrome.exe`
4. `%PROGRAMFILES(X86)%/Google/Chrome/Application/chrome.exe`
5. `%LOCALAPPDATA%/Google/Chrome/Application/chrome.exe`

見つからない場合は`FileNotFoundError`とする。

### 5.6 終了処理

- Google認証確認用コンテキストは`finally`で閉じる。
- DIGGLE初回確認用コンテキストは判定後に閉じる。
- DIGGLE手動認証用コンテキストは`finally`で閉じる。
- 後続処理用コンテキストは月次業務全体の`finally`で閉じる。
- 終了済みコンテキストの`PlaywrightError`はDEBUGログを出力して無視する。

## 6. 画面仕様

### 6.1 対象選択画面

| 項目 | 種別 | 動作 |
|---|---|---|
| 処理対象年月 | テキスト入力 | `YYYY-MM`形式 |
| ステータス再読込 | ボタン | 入力年月のJSONを再読込 |
| 実行 | チェックボックス | 処理対象を選択 |
| 処理 | ラベル | バックログ機能名を表示 |
| 現在の状態 | ラベル | 未処理・処理済を表示 |
| キャンセル | ボタン | 選択せず終了 |
| 実行 | ボタン | 入力検証後、選択を確定 |

対象年月欄のフォーカスアウト、またはEnterキー押下でもステータスを再読み込みする。

### 6.2 Google認証判定Locator

認証済み候補：

- `[aria-label*='Google アカウント']`
- `[aria-label*='Google Account']`
- `a[href*='myaccount.google.com']`

未認証候補：

- `a[href*='accounts.google.com/ServiceLogin']`
- `a[href*='accounts.google.com/signin']`
- 「ログイン」または「Sign in」のボタン・リンク

### 6.3 DIGGLE認証判定

- 認証済み：パスが`/dashboard`または`/dashboard/`配下
- 未認証：ホストが`app.diggle.jp`、パスが`/users/sign_in`

### 6.4 待機条件

| 処理 | 設定値・時間 |
|---|---|
| 通常画面操作 | `diggle.timeout_ms` |
| ページ遷移 | `diggle.navigation_timeout_ms` |
| Google認証判定 | `google.authentication_detection_timeout_ms` |
| Google手動認証 | `google.manual_sign_in_timeout_ms` |
| DIGGLE認証判定 | `diggle.authentication_detection_timeout_ms` |
| DIGGLE手動認証 | `diggle.manual_sign_in_timeout_ms` |
| Google画面要素 | 3,000ミリ秒 |
| DIGGLE入力欄 | 5,000ミリ秒 |

## 7. データ仕様

### 7.1 `ExecutionSelection`

| 項目 | 型 | 内容 |
|---|---|---|
| `target_month` | `date` | 対象月の1日 |
| `selected_categories` | `tuple[ProcessCategory, ...]` | 利用者が選択した処理分類 |

### 7.2 処理状態

| 列挙値 | 表示値 |
|---|---|
| `NOT_PROCESSED` | 未処理 |
| `COMPLETED` | 処理済 |

### 7.3 現在実装されている処理分類

| 処理分類 | バックログ | 機能名 | ステータス管理 |
|---|---:|---|---:|
| `GET_INPUT_FILES` | No.2 | 準備ファイル読込 | 対象外 |
| `DOWNLOAD_DIGGLE_CSV` | No.3 | 取込ファイル一括ダウンロード | 対象 |
| `CREATE_KB_COS` | No.6 | 売上原価取込（100-2） | 対象 |

対象選択画面には、現時点ではNo.3とNo.6が表示される。

### 7.4 ステータスファイル

保存先：

`logs/status/YYYY-MM.json`

構造：

- `target_month`
- `processes`
  - 処理分類識別子
    - `label`
    - `status`

不足する分類や不正なステータス値は「未処理」として補完する。

## 8. 設定仕様

| セクション | 設定 | 現在値 |
|---|---|---|
| `diggle` | `base_url` | `https://kirin-kb.diggle.jp` |
| `diggle` | `timeout_ms` | 30000 |
| `diggle` | `navigation_timeout_ms` | 60000 |
| `diggle` | `authentication_detection_timeout_ms` | 30000 |
| `diggle` | `manual_sign_in_timeout_ms` | 600000 |
| `google` | `docs_url` | `https://docs.google.com/` |
| `google` | `authentication_detection_timeout_ms` | 30000 |
| `google` | `manual_sign_in_timeout_ms` | 600000 |
| `browser` | `channel` | `chrome` |
| `browser` | `headless` | `true` |
| `browser` | `executable_path` | `null` |
| `browser` | `user_data_dir` | `user_data` |
| `browser` | `slow_mo_ms` | 0 |
| `logging` | `path` | `logs` |
| `logging` | `level` | `INFO` |

環境変数は二重アンダースコアでネストを表し、例として`BROWSER__HEADLESS`、`BROWSER__EXECUTABLE_PATH`、`DIGGLE__BASE_URL`を使用できる。

## 9. エラー処理

| 分類 | 発生例 | 処理 |
|---|---|---|
| 入力エラー | 年月形式不正 | ダイアログ表示、入力継続 |
| ステータス読込エラー | JSON破損、アクセス拒否 | ダイアログ表示、確定中止 |
| 設定エラー | `config.yaml`なし、不正URL | 起動停止 |
| Chrome検出エラー | `chrome.exe`なし | `FileNotFoundError` |
| Google認証エラー | 状態不明、キャンセル | `RuntimeError` |
| DIGGLE認証エラー | 状態不明、最終確認失敗 | `RuntimeError` |
| タイムアウト | 手動認証超過 | 処理停止 |
| Playwrightエラー | ブラウザー・ページ操作失敗 | 終了コード4 |
| 予期しないエラー | 上記以外 | 終了コード10 |

Google手動認証タイムアウト時はChromeプロセスへ`terminate()`を送る。DIGGLE手動認証タイムアウトはPlaywright例外として上位へ伝播する。

## 10. 再実行・二重処理防止

- 起動処理は再実行可能である。
- 認証済みセッションが専用Chromeプロファイルに残っている場合、手動認証を省略する。
- 処理済項目は初期状態でチェックを外す。
- 利用者が再チェックした場合は再実行できる。
- 実行対象0件を禁止する検証は実装されていない。
- 認証結果が不明な場合は後続処理を開始しない。
- ステータスJSON保存時は一時ファイルを経由して置換する。

## 11. ログ仕様

- ロガー名：`diggle`
- 出力先：設定されたログディレクトリ
- ファイル名：`diggle_YYYYMMDD.log`
- 文字コード：UTF-8
- 時刻基準：日本時間
- 出力先：ファイルおよびコンソール

ログへ出力しない情報：

- Google/DIGGLEのパスワード
- MFA確認コード
- Cookie
- セッショントークン
- 認証ヘッダー
- Chromeプロファイル内の認証データ
- 個人情報を含む画面内容

## 12. クラス・関数仕様

| クラス・関数 | 責務 |
|---|---|
| `ExecutionSelection` | 対象年月と選択処理を保持 |
| `previous_month()` | 基準日の前月末日を返す |
| `parse_target_month()` | `YYYY-MM`を対象月1日の`date`へ変換 |
| `StartupWorkflow.select_execution_targets()` | GUI表示、ステータス読込、選択確定 |
| `StartupWorkflow.launch_chrome()` | 専用プロファイルで永続コンテキスト起動 |
| `StartupWorkflow.close_context_safely()` | コンテキストを安全に終了 |
| `StartupWorkflow.get_page()` | 先頭ページ取得、なければ新規作成 |
| `StartupWorkflow.resolve_chrome_executable()` | Chrome実行ファイルを特定 |
| `StartupWorkflow.run_manual_google_sign_in()` | 通常ChromeでGoogle手動認証 |
| `StartupWorkflow.ensure_google_authenticated()` | Google認証済みを保証 |
| `StartupWorkflow.prepare_authenticated_diggle_page()` | DIGGLE認証済みページを準備 |

### 12.1 呼出し関係

`main.main()`  
→ `DiggleMonthlyWorkflow.run()`  
→ `StartupWorkflow.select_execution_targets()`  
→ `DiggleMonthlyWorkflow._run_async()`  
→ `StartupWorkflow.ensure_google_authenticated()`  
→ `StartupWorkflow.prepare_authenticated_diggle_page()`  
→ `BacklogWorkflowRunner.run()`  
→ `StartupWorkflow.close_context_safely()`

## 13. テスト・確認項目

### 13.1 正常系

1. 初回起動時、前月が対象年月に設定される。
2. ステータスJSONがない場合、初期JSONが作成される。
3. 未処理項目がチェック状態で表示される。
4. 処理済項目が未チェックで表示される。
5. Google認証済みの場合、手動認証を要求しない。
6. DIGGLE認証済みの場合、手動サインインを要求しない。
7. 認証済みの`LoginPage`が後続処理へ渡される。
8. 後続処理終了後、ブラウザーコンテキストが閉じられる。
9. 正常終了時、実行状況画面に「完了」が表示される。

### 13.2 異常系

1. `2026-9`や空欄は入力エラーとなる。
2. ステータスJSON破損時は読込エラーとなる。
3. Chrome本体が見つからない場合は停止する。
4. Google認証状態を判定できない場合は停止する。
5. Google手動認証タイムアウト時はChromeを終了する。
6. Google認証後の再確認失敗時は停止する。
7. DIGGLE認証状態を判定できない場合は停止する。
8. DIGGLE手動サインインタイムアウト時は停止する。
9. DIGGLE最終認証確認失敗時は後続処理を開始しない。

### 13.3 終了処理

1. 対象選択画面のキャンセル・閉じる操作で終了コード0となる。
2. 認証確認用コンテキストが常に閉じられる。
3. 終了済みコンテキストを再度閉じても異常終了しない。
4. `KeyboardInterrupt`時にエラー通知される。
5. ログハンドラーが終了時に解除される。
