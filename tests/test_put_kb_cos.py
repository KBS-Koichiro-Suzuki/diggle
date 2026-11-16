import csv
from datetime import date
from pathlib import Path

from services.csv_service import replace_records
from services.put_kb_cos import _rename_for_month, create_record, execute, format_record


def test_format_record() -> None:
    row = [None] * 30
    row[26], row[27], row[28], row[29] = 1234, 5678, -9000, 12.5
    result = format_record(row)
    assert result[26:30] == ["1,234", "5,678 JPY", "-9,000", "13"]


def test_replace_records_keeps_header(tmp_path: Path) -> None:
    path = tmp_path / "100-2_01.csv"
    path.write_text("A,B\r\nold,row\r\n", encoding="cp932")
    replace_records(path, [["new", "row"]], encoding="cp932")
    with path.open(encoding="cp932", newline="") as stream:
        assert list(csv.reader(stream)) == [["A", "B"], ["new", "row"]]


def test_rename_for_month(tmp_path: Path) -> None:
    path = tmp_path / "100-2_01.csv"
    path.write_text("header\r\n", encoding="cp932")
    assert _rename_for_month(path, date(2026, 10, 1)).name == "100-2_10.csv"


def test_create_record() -> None:
    """対象年とExcelデータからCSVレコードを生成できることを確認する。"""
    row = ["A"] * 30

    # AB、AC、AD、AE相当の列には数値を設定する
    row[26] = 1_234
    row[27] = 5_678
    row[28] = 9_000
    row[29] = 12.5

    result = create_record(
        row,
        date(2026, 10, 1),
    )

    assert result[0] == "2026"
    assert result[1] == "A"

    # CSV先頭に年が追加されるため、元のインデックスから1ずれる
    assert result[27] == "1,234"
    assert result[28] == "5,678 JPY"
    assert result[29] == "9,000"
    assert result[30] == "13"


def test_execute() -> None:
    execute(date.today())