import pandas as pd
import pytest

from scripts.etl_retail_sales import clean_and_transform


@pytest.mark.parametrize("field,value", [
    ("quantity", "0"), ("quantity", "-1"), ("quantity", "2.5"), ("quantity", "2147483648"),
    ("unit_price", "free"), ("unit_price", "-0.01"), ("unit_cost", "-1.30"),
    ("unit_cost", "Infinity"), ("unit_price", "NaN"), ("unit_price", "12.345"),
    ("discount_pct", "-0.1"), ("discount_pct", "0.5001"), ("discount_pct", "0.10001"),
    ("product_id", "P12"), ("customer_id", "bad"), ("order_id", "O1"),
    ("transaction_id", "T00000A"), ("order_date", "31/01/2025"), ("order_date", "20250201"),
    ("order_date", "2025-02-29"), ("brand", "bad\x00value"),
])
def test_invalid_domain_values(line, field, value):
    line[field] = value
    valid, errors = clean_and_transform(line)
    assert valid.empty
    assert errors.iloc[0][field] == value
    assert errors.rejection_reason.tolist() == ["invalid " + field]


def test_nulls_are_attributed_to_the_correct_row(mixed):
    rows = mixed.iloc[:3].copy()
    rows.loc[0, "brand"] = pd.NA
    rows.loc[1, "city"] = "  "
    rows.loc[2, "customer_id"] = None
    clean, errors = clean_and_transform(rows)
    assert clean.empty
    assert errors.rejection_reason.tolist() == ["missing brand", "missing city", "missing customer_id"]


def test_clean_whitespace_and_case_preserve_product_spelling(line):
    clean, _ = clean_and_transform(line.assign(region=" noRTH ", product_id=" p901 ",
                                             customer_segment="sMaLL    BUSINESS", product_name=" USB-C  Hub "))
    row = clean.iloc[0]
    assert (row.region, row.product_id, row.customer_segment, row.product_name) == (
        "North", "P901", "Small Business", "USB-C Hub")


def test_bad_first_occurrence_does_not_reserve_key(mixed):
    raw = mixed.iloc[[0, 5]].copy()
    raw.loc[0, "quantity"] = "0"
    valid, errors = clean_and_transform(raw)
    assert valid.quantity.tolist() == [5]
    assert errors.rejection_reason.tolist() == ["invalid quantity"]
