# `services/get_input_files.py`

## 責務
対象年月の共有フォルダからローカル `in` フォルダへ入力ファイルをコピーする。

## `execute(target_month)`
1. フォルダ名を `<年>年<月>月月次` で生成。
2. コピー元を `Path.home() / settings.paths.shared_folder / folder_name` とする。
3. コピー先は設定値ではなく `BASE_DIR / "in"` 固定。
4. コピー元の存在/フォルダ種別を検証。
5. `in` 直下の既存ファイルを削除。
6. コピー元直下の全ファイルを `shutil.copy2()`。
7. 件数をINFOログ出力。

## 留意点
コード内TODOとして、将来的にフォルダ名を `yyyy-MM` へ変更する意図が記載されている。
