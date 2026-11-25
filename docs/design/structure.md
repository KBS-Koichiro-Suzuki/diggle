# DIGGLE自動化ツール 構造設計書

## 1. 目的

本書は `diggle_sources.txt` に収録された現行ソースをリバースエンジニアリングし、DIGGLE月次業務自動化ツールのフォルダ構成、責務分担、主要処理フロー、モジュール間依存関係を整理したものである。

## 2. システム概要

本ツールは Python と Playwright を中心に、月次処理を以下の3分類で実行する。

1. **入力ファイル取得**: 共有フォルダから対象年月の入力ファイルをローカル `in` へコピーする。
2. **DIGGLE取込ファイル取得**: DIGGLEの実績データソース画面から対象CSVの最新版をダウンロードする。
3. **100-2_売上原価ファイル作成**: 売上原価Excelを読み込み、DIGGLE取込用CSVへ変換する。

対象年月と実行対象は Tkinter GUI で利用者が選択する。処理済み状態は対象年月単位のJSONとして `logs/status` に保持され、GUIの初期チェック状態と再実行判断に利用される。

## 3. フォルダ・ファイル構成

```text
src/
├─ main.py
├─ config.yaml
├─ config/
│  ├─ __init__.py
│  ├─ config.py
│  ├─ constants.py
│  └─ process_status.py
├─ core/
│  ├─ __init__.py
│  ├─ exceptions.py
│  └─ logger.py
├─ pages/
│  ├─ __init__.py
│  ├─ account_page.py
│  ├─ achievement_data_source_page.py
│  ├─ google_login_page.py
│  └─ login_page.py
├─ services/
│  ├─ __init__.py
│  ├─ csv_service.py
│  ├─ excel_service.py
│  ├─ get_input_files.py
│  ├─ process_status_service.py
│  └─ put_kb_cos.py
├─ in/                  # 入力ファイル配置先（実行時利用）
├─ data/                # DIGGLE CSV等の処理データ
├─ logs/                # 実行ログ
│  └─ status/           # 月次処理ステータスJSON
└─ user_data/           # Chrome自動化専用プロファイル
```

> 注: `in`、`data`、`logs`、`user_data` はソースファイル一覧には含まれていないが、実装上の参照先として存在する構成である。

## 4. レイヤー別責務

| レイヤー | 主な責務 | 主なモジュール |
|---|---|---|
| Entry / Orchestration | GUI、認証準備、処理順制御、終了コード | `main.py` |
| Config | YAML/.env/環境変数統合、定数、処理状態モデル | `config.*` |
| Core | 共通例外、ログ | `core.*` |
| Page Object | DIGGLE/Google画面操作 | `pages.*` |
| Service | ファイルI/O、Excel/CSV変換、状態永続化 | `services.*` |

現行実装では `workflows/` は存在せず、本来ワークフロー層に相当する認証・業務実行順序の制御が `main.py` に実装されている。

## 5. 起動から終了までの処理フロー

### 5.1 起動

`python main.py` → `main()`

1. `ProcessStatusService` を生成。
2. `select_execution_targets()` で Tkinter GUI を表示。
3. 対象年月を `yyyy-MM` で指定。
4. `logs/status/<yyyy-MM>.json` から処理状態を読み込む。
5. 未処理の分類を初期選択し、利用者が実行対象を確定。
6. 対象がなければ正常終了。
7. `asyncio.run(async_main(...))` で非同期処理を開始。

### 5.2 認証準備

`async_main()` は Playwright を開始し、以下の順で認証状態を準備する。

#### Google認証

`ensure_google_authenticated()`

- Playwright + Chrome専用プロファイルで `docs.google.com` を開く。
- `GoogleLoginPage` がURLと画面要素から認証状態を判定。
- 未認証の場合、通常Chromeを同じ `user_data_dir` で起動し、利用者に手動認証を依頼。
- Chrome終了後、Playwrightで再確認する。

#### DIGGLE認証

`prepare_authenticated_diggle_page()`

- DIGGLEルートURLを開く。
- `LoginPage.detect_authentication_state()` が `/dashboard` または `app.diggle.jp/users/sign_in` を判定。
- 未認証なら headless=False のChromeを起動し、利用者の手動サインインを待つ。
- 認証後、通常設定のChromeを再起動し、サインイン済みであることを再確認する。

### 5.3 月次処理

`run_automation()` は `ProcessCategory` の定義順で、選択された処理のみ実行する。

```text
GET_INPUT_FILES
    ↓
services.get_input_files.execute()
    ↓
完了状態をJSON保存

DOWNLOAD_DIGGLE_CSV
    ↓
pages.AchievementDataSourcePage.download_latest_csv_files()
    ↓
完了状態をJSON保存

CREATE_KB_COS
    ↓
services.put_kb_cos.execute()
    ↓
完了状態をJSON保存
```

各分類は正常終了した直後に `mark_completed()` されるため、後続処理で失敗しても完了済み分類の状態は保持される。

## 6. 主要データフロー

### 6.1 入力ファイル取得

```text
共有フォルダ
  └─ <yyyy>年<m>月月次/
       ↓ copy2
src/in/
```

コピー前に `in` 直下の既存ファイルを削除する。サブディレクトリは削除対象外。

### 6.2 DIGGLE実績データ取得

```text
DIGGLE /achievement_data_sources
  ↓ 一覧走査
対象prefixごとに最新年月を選択
  ↓ 詳細画面
「元ファイルのダウンロード」
  ↓
src/data/<DIGGLE上のtitle>
```

対象prefixは `100-1`, `100-2`, `110`, `120`, `130`, `140`, `150`, `160`。

### 6.3 売上原価CSV作成

```text
paths.input
  └─ 「原価」を含む xlsx/xlsm 1件
       ↓ 必要時 Excel COM再計算
       ↓ openpyxl(data_only=True)
       ↓ 新02!B4:AE<最終行>
       ↓ 列書式変換 + 対象年付加
paths.output
  └─ 「100-2」を含む csv 1件
       ↓ ヘッダ保持、2行目以降置換
       ↓ ファイル名末尾2桁を対象月へ変更
最終CSV
```

## 7. モジュール依存関係

```text
main
├─ config.config
├─ config.constants
├─ config.process_status
├─ core.logger
├─ pages.achievement_data_source_page
├─ pages.google_login_page
├─ pages.login_page
├─ services.get_input_files
├─ services.put_kb_cos
└─ services.process_status_service

services.put_kb_cos
├─ config.config
├─ config.constants
├─ core.exceptions
├─ core.logger
├─ services.csv_service
└─ services.excel_service

pages.*
├─ config.config
└─ core.logger

core.logger
└─ config.config
```

## 8. 外部ライブラリ・実行基盤

| 種別 | 利用技術 | 用途 |
|---|---|---|
| Browser Automation | `playwright.async_api` | Chrome操作、認証確認、CSVダウンロード |
| GUI | `tkinter` | 対象年月・処理分類の選択 |
| Settings | `pydantic`, `pydantic-settings` | YAML/.env/環境変数の統合・型検証 |
| YAML | `YamlConfigSettingsSource` | `config.yaml` 読込 |
| Excel | `openpyxl` | 計算済み値の読込 |
| Excel COM | `pywin32` (`win32com.client`, `pythoncom`) | Excel本体での完全再計算 |
| CSV | Python標準 `csv` | CSV更新 |
| Logging | Python標準 `logging` | 日次ログ出力 |

## 9. 状態管理・再実行性

処理状態は `logs/status/<yyyy-MM>.json` に保存する。

- 状態: `未処理` / `処理済`
- 未作成月は全分類 `未処理` で生成。
- GUIでは未処理を初期チェック、処理済みを初期未チェックとする。
- 利用者は処理済み分類も手動で再選択可能。
- JSON保存は `.json.tmp` を経由して `replace()` するため、途中書込みによる破損を抑制する。

## 10. 実装上の留意点

1. `main.py` にGUI、Chrome起動、Google/DIGGLE認証、月次処理オーケストレーションが集中している。
2. `pages/account_page.py` のみ Playwright同期APIを使用しており、他の主要Page Objectは非同期APIである。現行 `main.py` からは参照されていない。
3. `core/exceptions.py` に共通例外が定義されるが、現状は主に `FileSelectionError` のみ利用され、Playwright系は `RuntimeError` が多い。
4. `config.constants.TARGET_MONTH_FORMAT` が同一ファイル内で重複定義されている。
5. `config.yaml` の `paths.input/output` と `get_input_files.py` の出力先にはズレがあり、後者は `BASE_DIR / "in"` を固定使用する。
6. `AchievementDataSourcePage` はダウンロード前に保存先直下の全ファイルを削除するため、`data` に他用途ファイルを混在させない運用が必要である。
