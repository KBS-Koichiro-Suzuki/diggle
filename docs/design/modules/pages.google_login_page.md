# `pages/google_login_page.py`

## 責務
Google Docsへの遷移結果からGoogle認証状態を判定する。

## 状態
`SIGNED_IN`, `SIGN_IN_REQUIRED`, `UNKNOWN`。

## 判定方法
- hostが `accounts.google.com`: 未認証。
- hostが `docs.google.com`: アカウント表示要素があれば認証済み、サインイン導線があれば未認証。
- その他: UNKNOWN。

日本語/英語の `aria-label`、ログイン/Sign in表記の両方を考慮する。

## 依存関係
`settings.google`, `logger`, `playwright.async_api`, `urllib.parse`。
