import csv
import sys

import pytest

from scripts import etl_retail_sales as etl
from scripts import pg_load_and_verify as pg


@pytest.mark.parametrize("issue,expected", [
    ("empty", "Missing"), ("header", "No data"), ("missing", "order_date"),
    ("duplicate", "Duplicate"), ("unexpected", "unexpected"),
    ("short", "Wrong field"), ("long", "Wrong field"),
])
def test_invalid_structure(tmp_path, issue, expected):
    header = ",".join(etl.REQUIRED_COLUMNS)
    contents = {"empty": "", "header": header, "missing": header.replace("order_date,", ""),
                "duplicate": header + ",city", "unexpected": header + ",other",
                "short": header + "\na,b", "long": header + "\n" + "," * 16}
    path = tmp_path / "sales.csv"
    path.write_text(contents[issue], encoding="utf8")
    with pytest.raises(ValueError, match=expected):
        etl.load_raw_data(path)


def test_unclosed_quoted_field(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text(",".join(etl.REQUIRED_COLUMNS) + '\n"abc,123')
    with pytest.raises(csv.Error):
        etl.load_raw_data(path)


def test_corrupt_byte_stream(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_bytes(b"\xff\xff")
    with pytest.raises(UnicodeDecodeError):
        etl.load_raw_data(path)


def test_bom_reordered_header_and_quoted_comma(tmp_path, line):
    path = tmp_path / "sales.csv"
    line["city"] = "Pune, India"
    line[line.columns[::-1]].to_csv(path, index=False, encoding="utf-8-sig")
    raw = etl.load_raw_data(path)
    clean, _ = etl.clean_and_transform(raw)
    assert clean.columns.tolist() == etl.CLEAN_COLUMNS
    assert clean.iloc[0].city == "Pune, India"
    assert clean.iloc[0].date_key == 20250131
    assert clean.quantity.dtype.kind in "iu"


def test_db_requires_dedicated_database(monkeypatch, tmp_path):
    monkeypatch.setattr(pg, "ROOT", tmp_path)
    monkeypatch.setenv("PGDATABASE", "other")
    with pytest.raises(ValueError, match="dedicated"):
        pg.db_config()
    with pytest.raises(ValueError, match="Unsafe"):
        pg.prepare_schema(None, "public")


def test_connection_failure_does_not_print_driver_details(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(pg, "ROOT", tmp_path)
    monkeypatch.setenv("PGDATABASE", "retail_portfolio")
    monkeypatch.setattr(sys, "argv", ["loader"])

    def unavailable(**kwargs):
        raise pg.psycopg2.OperationalError("private driver details")

    monkeypatch.setattr(pg.psycopg2, "connect", unavailable)
    with pytest.raises(SystemExit) as exc:
        pg.main()
    assert exc.value.code == 1
    error = capsys.readouterr().err
    assert "Database operation failed" in error and "private driver details" not in error
