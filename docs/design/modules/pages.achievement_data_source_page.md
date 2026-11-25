# `pages/achievement_data_source_page.py`

## 責務
DIGGLE実績データソース画面から、指定8プレフィックスそれぞれの最新CSVを選定・ダウンロードする。

## 対象
`100-1`, `100-2`, `110`, `120`, `130`, `140`, `150`, `160`

## `DataSourceTarget`
プレフィックス、title、年、月を保持する不変dataclass。

## 主処理 `download_latest_csv_files(save_dir)`
1. 保存先を作成。
2. 保存先直下の既存ファイルを全削除。
3. `/achievement_data_sources` を開く。
4. 一覧テーブル `table.ui.selectable` を走査。
5. `td[title]` のtitleから対象prefixと年月を抽出。
6. prefixごとに最新年月を選定。
7. 不足prefixをwarning。
8. prefix定義順に詳細画面を開き「元ファイルのダウンロード」を実行。
9. 一覧上のtitleを保存ファイル名として `save_as()`。

## 年月判定
正規表現で `YYYYMM-MM` を検索し、開始年と終了月を `(year, month)` として採用する。

## 依存関係
`playwright.async_api`, `settings`, `logger`, `pathlib`, `re`。

## リスク/前提
- 保存先直下の全ファイルを削除する。
- DOMはSemantic UI系のclass/roleと表示文言に依存する。
- 対象prefix不足はエラーではなくスキップ継続する。
