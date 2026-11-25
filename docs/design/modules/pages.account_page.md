# `pages/account_page.py`

## 責務
DIGGLEのアカウントメニューからログアウトするPage Object。

## `logout()`
1. 「アカウント」をクリック。
2. 「ログアウト」表示待ち。
3. ログアウトクリック。
4. `input[value="ログイン"]` の表示を確認。
5. debugログを出力。

## 依存関係
`playwright.sync_api.Page`, `settings`, `logger`。

## 留意点
このモジュールだけ同期Playwright APIを使用する。現行の非同期 `main.py` からは参照されていない。
