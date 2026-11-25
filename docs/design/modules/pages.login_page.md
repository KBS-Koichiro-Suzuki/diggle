# `pages/login_page.py`

## 責務
DIGGLE開始URLへの接続、認証状態判定、手動サインイン完了待機を行う。

## 認証判定
- `/dashboard` または配下: `SIGNED_IN`
- `app.diggle.jp/users/sign_in`: `SIGN_IN_REQUIRED`
- タイムアウト/その他: `UNKNOWN`

## 手動サインイン
`wait_for_manual_sign_in()` は最初の可視inputへフォーカスし、dashboard遷移を最大 `manual_sign_in_timeout_ms` 待つ。

## 依存関係
`settings.diggle`, `logger`, `playwright.async_api`。
