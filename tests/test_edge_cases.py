from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

from scripts import etl_retail_sales as etl


def test_all_null_record(tmp_path):
    path = tmp_path / "null.csv"
    path.write_text(",".join(etl.REQUIRED_COLUMNS) + "\n" + "," * 15 + "\n")
    report = etl.run_pipeline(path, tmp_path)
    assert report["accepted"] == 0 and report["reasons"] == {"missing transaction_id": 1}
    assert report["metrics"]["avg_net_per_line"] is None


def test_cutoff_inclusive_with_leap_day(line):
    raw = line.assign(order_date="2024-02-29")
    clean, _ = etl.clean_and_transform(raw, date(2024, 2, 29))
    assert clean.date_key.tolist() == [20240229]
    _, errors = etl.clean_and_transform(raw, date(2024, 2, 28))
    assert errors.rejection_reason.tolist() == ["future order_date"]


def test_utf8_round_trip(tmp_path, line):
    raw = tmp_path / "utf8.csv"
    line.assign(city="पुणे", product_name="Café Lamp").to_csv(raw, index=False)
    etl.run_pipeline(raw, tmp_path)
    saved = pd.read_csv(tmp_path / "retail_sales_clean.csv")
    assert (saved.iloc[0].city, saved.iloc[0].product_name) == ("पुणे", "Café Lamp")


@pytest.mark.smoke
def test_larger_deterministic_batch(line):
    size = 10000
    batch = pd.DataFrame([line.iloc[0].to_dict()] * size)
    batch["transaction_id"] = [f"T{i:06d}" for i in range(size)]
    clean, rejected = etl.clean_and_transform(batch)
    assert len(clean) == size and rejected.empty
    assert clean.net_sales.sum() == Decimal("2254500.00")
