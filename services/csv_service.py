from __future__ import annotations

import csv
from collections.abc import Iterable, Sequence
from pathlib import Path


def replace_records(path: Path, records: Iterable[Sequence[str]], *, encoding: str) -> None:
    """既存CSVのタイトル行を保持し、2行目以降を安全に置換する。"""
    with path.open(encoding=encoding, newline="") as stream:
        header = next(csv.reader(stream), None)
    if header is None:
        raise ValueError(f"タイトル行がありません: {path.name}")
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        with temporary.open("w", encoding=encoding, newline="") as stream:
            writer = csv.writer(stream, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
            writer.writerow(header)
            writer.writerows(records)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
