"""Frozen controls from a separate integer-paise cross-check of the raw sample."""
import csv
from decimal import Decimal as D

from scripts import etl_retail_sales as etl


def test_all_lines_against_raw_integer_paise(sample):
    by_id = sample.set_index("transaction_id")
    with etl.INPUT.open(encoding="utf-8-sig", newline="") as stream:
        for source in csv.DictReader(stream):
            row = by_id.loc[source["transaction_id"]]
            units = int(source["quantity"])
            gross = units * int(D(source["unit_price"]) * 100)
            cost = units * int(D(source["unit_cost"]) * 100)
            basis_points = int(D(source["discount_pct"]) * 10000)
            discount = (gross * basis_points + 5000) // 10000
            assert [row[k] * 100 for k in etl.FINANCIAL_COLUMNS] == [
                gross, discount, gross - discount, cost, gross - discount - cost
            ]


def test_unfiltered_power_bi_controls(sample):
    assert len(sample) == sample.transaction_id.nunique() == 1600
    assert sample.quantity.sum() == 3402
    assert sample.net_sales.sum() == D("6948735.24")
    assert sample.gross_profit.sum() == D("2321075.24")
    assert etl.validate_output(sample)["gross_margin_pct"] == "33.40"
    assert (sample.order_date.min(), sample.order_date.max()) == ("2025-01-01", "2025-12-31")


def test_months_and_quarters(sample):
    month = sample.order_date.str[5:7].astype(int)
    assert sample.groupby(month).net_sales.sum().tolist() == list(map(D, [
        "771716.74", "495379.40", "574272.95", "604435.15", "560854.75", "484220.56",
        "635970.33", "538824.66", "460626.10", "588091.07", "648779.35", "585564.18"
    ]))
    assert sample.groupby((month - 1) // 3).net_sales.sum().tolist() == list(map(D, [
        "1841369.09", "1649510.46", "1635421.09", "1822434.60"
    ]))


def test_profit_rank_differs_from_sales_rank(sample):
    categories = sample.groupby("category")[["net_sales", "gross_profit"]].sum()
    assert categories.net_sales.sort_values(ascending=False).index[:3].tolist() == ["Electronics", "Furniture", "Home"]
    assert categories.gross_profit.sort_values(ascending=False).index[:3].tolist() == ["Electronics", "Home", "Furniture"]
    assert round(100 * categories.loc["Electronics", "net_sales"] / sample.net_sales.sum(), 2) == D("31.96")


def test_product_concentration_and_volume(sample):
    sales = sample.groupby("product_name").net_sales.sum().sort_values(ascending=False)
    assert sales.index[0] == "Office Chair" and sales.index[-1] == "Ball Pen Set"
    assert round(100 * sales.iloc[:5].sum() / sales.sum(), 2) == D("52.41")
    assert sample.groupby("product_name").quantity.sum().idxmax() == "Smart Watch"


def test_geography_and_segment_use_sale_time_values(sample):
    assert sample.groupby("region").net_sales.sum().to_dict() == {
        "Central": D("1506851.04"), "North": D("1454111.19"), "West": D("1363423.43"),
        "East": D("1335324.87"), "South": D("1289024.71")
    }
    assert sample.groupby("customer_segment").net_sales.sum().to_dict() == {
        "Consumer": D("4529465.09"), "Corporate": D("962902.97"), "Small Business": D("1456367.18")
    }
    selected = sample[(sample.category == "Electronics") & (sample.region == "North")]
    assert selected.net_sales.sum() == D("486010.79") and selected.quantity.sum() == 213
