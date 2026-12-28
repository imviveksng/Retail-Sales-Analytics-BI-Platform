from decimal import Decimal as D

import pytest

from scripts.etl_retail_sales import FINANCIAL_COLUMNS, calculate_financials, clean_and_transform, validate_output


@pytest.mark.parametrize("qty,price,cost,rate,expected", [
    (3, "19.95", "10.25", "0.10", ("59.85", "5.99", "53.86", "30.75", "23.11")),
    (1, "0.05", "0.03", "0.50", ("0.05", "0.03", "0.02", "0.03", "-0.01")),
    (2, "200", "20", "0", ("400", "0", "400", "40", "360")),
    (7, "0.10", "0.01", "0.075", ("0.70", "0.05", "0.65", "0.07", "0.58")),
])
def test_line_ledger(qty, price, cost, rate, expected):
    result = calculate_financials(qty, D(price), D(cost), D(rate))
    assert [result[k] for k in FINANCIAL_COLUMNS] == list(map(D, expected))


def test_mixed_profit_and_loss_weighted_margin(mixed):
    clean, _ = clean_and_transform(mixed)
    totals = validate_output(clean)
    assert totals["gross_sales"] == "726.25"
    assert totals["discount_amount"] == "75.05"
    assert totals["net_sales"] == "651.20"
    assert totals["total_cost"] == "475.00"
    assert totals["gross_profit"] == "176.20"
    assert totals["gross_margin_pct"] == "27.06"
    assert totals["avg_net_per_line"] == "217.07"


def test_zero_revenue_has_undefined_margin(line):
    clean, _ = clean_and_transform(line.assign(unit_price="0"))
    totals = validate_output(clean)
    assert totals["gross_margin_pct"] is None
    assert totals["avg_net_per_line"] == "0.00"
    assert totals["gross_profit"] == "-160.00"
