import csv
import json
import logging
import sys
from pathlib import Path

import pytest

from scripts import etl_retail_sales as etl


FIXTURE = Path(__file__).parent / "fixtures/mixed.csv"


def test_mixed_batch_publishes_auditable_files(tmp_path, caplog):
    caplog.set_level(logging.INFO)
    quality = etl.run_pipeline(FIXTURE, tmp_path)
    assert quality["accepted"] == quality["rejected"] == 3
    assert quality["reasons"] == {"invalid order_date": 1, "invalid quantity": 1,
                                  "duplicate transaction_id": 1}
    with (tmp_path / "retail_sales_rejected.csv").open(encoding="utf8") as stream:
        assert next(csv.DictReader(stream))["order_date"] == "2025-02-30"
    assert "Accepted 3, rejected 3" in caplog.text
    assert json.loads((tmp_path / "quality_report.json").read_text()) == quality
    assert "T900001" not in caplog.text


def test_missing_file_creates_no_outputs(tmp_path):
    with pytest.raises(FileNotFoundError):
        etl.run_pipeline(tmp_path / "missing.csv", tmp_path)
    assert not list(tmp_path.iterdir())


def test_second_run_is_byte_identical(tmp_path):
    etl.run_pipeline(FIXTURE, tmp_path)
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    etl.run_pipeline(FIXTURE, tmp_path)
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_reference_is_read_only_and_failure_preserves_prior_output(tmp_path):
    baseline = tmp_path / "baseline.json"
    baseline.write_text('{"units": 33}')
    previous = tmp_path / "retail_sales_clean.csv"
    previous.write_text("previous batch")
    with pytest.raises(ValueError, match="Reference"):
        etl.run_pipeline(etl.INPUT, tmp_path, baseline)
    assert baseline.read_text() == '{"units": 33}'
    assert previous.read_text() == "previous batch"


def test_cannot_overwrite_source_or_sample_with_custom_batch(tmp_path):
    with pytest.raises(ValueError, match="input"):
        etl.run_pipeline(tmp_path / "retail_sales_clean.csv", tmp_path)
    with pytest.raises(ValueError, match="separate"):
        etl.run_pipeline(FIXTURE, etl.PROCESSED)


def test_custom_cli_requires_both_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["etl", "--input", str(FIXTURE)])
    with pytest.raises(SystemExit) as exc:
        etl.main()
    assert exc.value.code == 2
    monkeypatch.setattr(sys, "argv", ["etl", "--input", str(FIXTURE), "--output-dir", str(tmp_path)])
    etl.main()
    assert (tmp_path / "retail_sales_clean.csv").is_file()


def test_read_only_reference_matches_export_without_changing_it(tmp_path):
    reference = etl.REFERENCE.read_bytes()
    result = etl.run_pipeline(etl.INPUT, tmp_path, etl.REFERENCE)
    assert result["metrics"] == json.loads(reference)
    assert etl.REFERENCE.read_bytes() == reference
    for path in tmp_path.iterdir():
        assert path.read_text(encoding="utf8") == (etl.PROCESSED / path.name).read_text(encoding="utf8")


def test_cli_reports_malformed_input(tmp_path, monkeypatch, capsys):
    raw = tmp_path / "empty.csv"
    raw.touch()
    monkeypatch.setattr(sys, "argv", ["etl", "--input", str(raw), "--output-dir", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        etl.main()
    assert exc.value.code == 1
    assert "Missing required columns" in capsys.readouterr().err
