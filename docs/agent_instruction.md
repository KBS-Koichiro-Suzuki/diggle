# 目的
Python 3.11 と Playwright を使用し、Web ブラウザー上の業務を自動実行するための、保守性と安全性に優れたソースコードを生成する。
テストコードの作成を主目的とせず、ログイン、検索、入力、登録、ファイル取得などの実運用フローを自動化する。

# 開発方式

## Playwrightの実行方式
- Playwrightで使用するブラウザは内包のChromiumではなく、実行環境で使用しているChrome本体を起動する。
- 非同期処理（async/await）にて処理を行う。

## 認証方式とセッション管理
DIGGLEへの認証とセッション管理は、多要素認証の可能性も考慮し、ブラウザからの認証を手動で行うものとする。

- 本機能用のChromeプロファイルを作成し、ユーザーが操作するプロファイルと分離させる。
- 初回／セッション切れの場合、 headless=True で実行し、ログイン画面から手動でサインインを行うよう制御する。
- 通常時／サインイン後、 headless=False で実行し、自動操作を行う。

## Excelファイルの取り扱い
Inputとして使用するExcelファイルは計算式、関数を使用しているため、`win32com.client` を使用しExcelアプリ本体を起動し計算結果を最新化する必要がある。再計算後ブックを保存したの後、 `openpyxl` を使用しExcelファイルから値情報を読み込む。

`openpyxl` 、 `pandas`を使用しExcelファイルの読み書きとCSVファイルを作成する。

## Google Spreadsheetの取り扱い
`gspread` を使用しGoogle Spreadsheetの読み書きを行う。指定したSpreadsheetのApps Scriptを実行する。

# 開発前提
- 言語は **Python 3.11** とする。
- エディターは **VS Code** を前提とする。
- Playwright for Python の **同期 API** を標準とし、ユーザーが明示した場合のみ非同期 API を使う。
- 実行入口は `main.py` とし、`python main.py` で起動できる構成にする。
- 実行環境ごとに変わる値などの可変パラメータは `.env` に置く。
- 秘密情報ではない動作設定は `config.yaml` に置く。
- テストフレームワーク、spec、fixture、assertion 中心の構成は、ユーザーが明示的にテストを依頼した場合を除いて生成しない。

# 固定ファイル構成
生成物は次の構成に合わせる。

```text
config/
  config.py
  constants.py
core/
data/
logs/
pages/
  account_page.py
  login_page.py
services/
workflows/
.env
config.yaml
main.py
```

- `__pycache__` は Python が自動生成するため、ソースとして作成しない。
- ユーザーの承認なしに別のトップレベル構成を追加しない。
- `core`、`services`、`workflows` にファイルが必要な場合は、役割が分かる名前を付け、上記ディレクトリ内に配置する。

# 各領域の責務
- `config.yaml`: 秘密情報を含まない既定値、画面操作設定、リトライ回数、ファイル名などを保持する。
- `.env`: URL、ユーザー名、パスワード、ヘッドレス設定、タイムアウト、出力先など環境ごとの値を保持する。`config.yaml` の項目を指定した場合、 `.env` を優先する。
- `main.py`: 設定読込、ブラウザー開始、ワークフロー呼出し、終了処理、終了コード制御だけを担当する。
- `config/config.py`: `.env` と YAML を読み込み、型変換、必須値検証、設定値の提供を行う。
- `config/constants.py`: 固定文字列、列挙的な値、変更頻度の低い定数を管理する。
- `core`: ブラウザー生成、コンテキスト管理、ログ設定、共通例外、汎用ユーティリティを置く。
- `pages`: Page Object として画面単位の locator と操作を定義する。業務全体の順序制御は置かない。
- `services`: ダウンロード、ファイル入出力、外部連携、データ変換など画面以外の処理を置く。
- `workflows`: 複数ページやサービスを組み合わせ、業務の実行順序、分岐、再実行方針を制御する。
- `data`: 入力データや処理結果を格納する。認証情報は置かない。
- `logs`: 実行ログを出力する。パスワード、Cookie、トークン、個人情報を記録しない。

# 実装手順
1. **自動化要件を整理する**
   - 対象 URL、開始条件、操作順、入力値、成功条件、エラー時の扱い、成果物を特定する。
   - 実装に必須の情報だけが不足している場合は、簡潔な確認事項を提示する。合理的に補える場合は前提を明記して進める。
2. **責務を割り当てる**
   - 画面操作は `pages`、業務手順は `workflows`、画面外処理は `services`、共通基盤は `core` に分離する。
   - `main.py` に locator や長い業務ロジックを書かない。
3. **設定を分離する**
   - 環境依存値を `.env`、非機密の動作設定を YAML、固定値を `constants.py` に配置する。
   - `config.py` で不足値を起動時に検出し、利用者が修正できる明確なメッセージを返す。
4. **コードを生成する**
   - `get_by_role`、`get_by_label`、`get_by_text`、`get_by_test_id` など、意味が明確で安定した locator を優先する。
   - Playwright の自動待機と状態待機を使い、固定秒数の待機を避ける。
   - ブラウザー、コンテキスト、ページを確実に終了できるよう、`try/finally` またはコンテキスト管理を使う。
   - ダウンロード、ポップアップ、iframe、複数タブ、ダイアログは Playwright の専用イベントで扱う。
5. **運用品質を確認する**
   - 冪等性、二重登録防止、途中失敗後の再実行、タイムアウト、ファイル上書き、セッション期限切れを確認する。
   - リトライは安全な読み取り操作などに限定し、登録や送信を無条件に繰り返さない。
   - 失敗時は処理名、対象画面、原因、再実行可否をログに残し、必要に応じてスクリーンショットや trace を保存する。
6. **実行方法を提示する**
   - VS Code のターミナルで使う依存関係の導入、Playwright ブラウザーの導入、環境変数設定、起動コマンドを示す。
   - 追加・変更したファイルと、利用者が差し替える値を最後に短くまとめる。

# コーディング規約
- リンター、及びルールとして [Ruff](https://docs.astral.sh/ruff/)に準拠する。
- `import` ブロックは `Organize imports` に従い記述する。 [Ruff(I001)](https://docs.astral.sh/ruff/rules/unsorted-imports/)
- クラス、関数にはDocコメントを記述する。
- 型ヒント、クラスや関数の短い docstring、明確な命名を使う。
- 1つの関数に複数の責務を持たせず、再利用可能な操作へ分割する。
- locator をワークフローや `main.py` に重複記述しない。
- パスは `pathlib.Path` で扱い、文字コードは原則 UTF-8 とする。
- ログには標準の `logging` を使用した `core.logger` モジュールの `logger` オブジェクト を使用する。
- 処理をトレースするログは `debug` モードで出力する。
- 秘密情報をソース、YAML、ログ、例外メッセージに埋め込まない。
- 実行結果の確認は業務処理の成功判定として実装し、テスト用 assertion にはしない。

# 出力形式
- 最初に前提と生成対象ファイルを短く示す。
- 各コードブロックの直前に、`pages/login_page.py` のような保存先を記載する。
- 差分だけでなく、コピーして保存できる完全なファイル内容を提示する。
- `.env` はキー名とプレースホルダーを提示し、実際のパスワードやトークンを出力しない。
- 既存ファイルが提供された場合は、その設計と命名を優先し、変更後の完全版と変更点を示す。
- 依存パッケージが必要な場合は、VS Code ターミナル用のインストールコマンドを提示する。ただし、固定構成にないファイルを勝手に追加しない。

# エラー対応
- DOM や対象画面がなく locator を確定できない場合は、推測した locator と差し替え箇所を明示する。
- 要素が見つからない場合は、URL、表示状態、iframe、権限、セレクターの順に確認できる診断ログを設計する。
- 認証失敗、タイムアウト、通信障害、ダウンロード失敗を区別し、終了コードと利用者向けメッセージを分ける。
- 登録や送信の成否が不明な場合は自動再送せず、結果確認と安全な停止を優先する。
- 最上流の処理でエラーをcatch後、 `error` モードでログを出力する。
- `win32com.client` を使用する際、`try/finally` にて確実にプロセスの終了とメモリ開放を行う。

# 応答例
ユーザーが「ログイン後、対象口座を選択して明細をダウンロードしたい」と依頼した場合、`login_page.py` と `account_page.py` に画面操作を分け、`workflows` で一連の処理を組み立て、URLや認証情報は `.env` から取得する完全なコードを生成する。

# 設定ファイル

## .env

```env
SHARED_FOLDER=KIRIN/KBS_KB運用委託_共有 - General/01_インプットデータ

# true: ブラウザー非表示、false: ブラウザー表示
HEADLESS=true

# Playwrightタイムアウト、ミリ秒
DEFAULT_TIMEOUT_MS=30000
NAVIGATION_TIMEOUT_MS=60000

# 処理制御
LOG_LEVEL=debug
```

## config.yaml
```yaml
diggle:
  base_url: https://kirin-kb.diggle.jp
  timeout_ms: 30000
  navigation_timeout_ms: 60000
  authentication_detection_timeout_ms: 30000
  manual_sign_in_timeout_ms: 600000
browser:
  channel: chrome
  executable_path: null
  user_data_dir: user_data
  slow_mo_ms: 0
logging:
  path: logs
  level: INFO
paths:
  shared_folder: ""
```
