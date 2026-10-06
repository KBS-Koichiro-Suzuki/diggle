# プログラム名
main.py

## 概要
本プロジェクトの起点となるメインモジュール。

`Playwright` のインスタンスを生成し処理を起動する。

## 前提

- `settings.deiggle.headless` (boolean値)により、`Playwright` のウィンドウ表示／非表示を制御する。この起動方法を「通常モード」と呼ぶ。
- `Playwright` で使用するブラウザは実行環境にインストールされているChromeを使用する。
- Chromeのプロファイルは `settings.browser.user_data_dir` で指定された実行ファイルが格納されたディレクトリ配下のフォルダに生成する。

## 依存モジュール
| 名前                        | モジュール                           |
| --------------------------- | ------------------------------------ |
| `settings`                  | `config.config`                      |
| `ExitCode`                  | `config.constants`                   |
| `logger`                    | `core.logger`                        |
| `AchievementDataSourcePage` | `pages.achievement_data_source_page` |
| `AuthenticationState`       | `pages.login_page`                   |
| `LoginPage`                 | `pages.login_page`                   |
| `get_input_files`           | `services`                           |


## 処理フロー

### 初期処理
1. `Playwright` を「通常モード」で起動し、DIGGLEのホームURL( `settings.diggle.base_url` ) へアクセスする。
2. [LoginPage](./pages/login_page.md#LoginPage) より遷移後のURLにより認証済であるかを判定する。
   1. DIGGLEのホームURL +  `/dashboard` の場合、自動処理を実行する。
   2. その他の場合、`Playwright` を終了し、認証処理を行う。

### 認証処理
[初期処理](#初期処理) の結果、承認処理を行う場合に当該処理を実施する。
1. `Playwright` を `headless=False` で起動する。
2. [LoginPage](./pages/login_page.md#LoginPage) にてサインインを行う。
3. 認証処理後、 `Playwright` を終了する。
4. 認証成功の場合、`Playwright` を「通常モード」で起動し自動処理を実行する。