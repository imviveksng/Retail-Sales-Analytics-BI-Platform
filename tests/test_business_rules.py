import pandas as pd
import pytest

from scripts import etl_retail_sales as etl


def test_ids_are_not_customer_orders(sample):
    counts = sample.groupby("order_id").size()
    assert (counts > 1).sum() == 468
    evidence = sample[sample.order_id == "O00663"]
    assert evidence.customer_id.nunique() == evidence.order_date.nunique() == 6
    totals = etl.validate_output(sample)
    assert totals["distinct_order_ids"] == 882
    assert "orders" not in totals and "aov" not in totals
    assert totals["avg_net_per_line"] == "4342.96"


def test_customer_attributes_vary_at_line_grain(sample):
    profile = etl.profile_data(sample, pd.DataFrame(columns=["rejection_reason"]))
    assert profile["customers_with_multiple_values"] == {"city": 339, "region": 329, "customer_segment": 276}
    assert profile["customers_with_any_change"] == 340
    assert profile["order_ids_with_multiple_customers"] == 468
    assert profile["order_ids_with_multiple_dates"] == 466
    assert sample.groupby("city").region.nunique().max() == 1


def test_conflicting_duplicate_keeps_first_valid_line(mixed):
    mixed.loc[5, "transaction_id"] = " t900001 "
    clean, errors = etl.clean_and_transform(mixed)
    assert clean.iloc[0].quantity == 2
    assert errors.iloc[-1].quantity == "5"
    assert errors.iloc[-1].rejection_reason == "duplicate transaction_id"
    with pytest.raises(ValueError, match="Duplicate"):
        etl.validate_output(pd.concat([clean, clean]))
