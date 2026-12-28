"""Run only when an isolated PostgreSQL database is supplied explicitly."""
import csv
import json
import sys
from contextlib import nullcontext
from decimal import Decimal as D

import psycopg2
import pytest

from scripts import pg_load_and_verify as pg

pytestmark = pytest.mark.integration


def test_database_roundtrip_and_repeat_load(database, small_batch, tmp_path):
    conn, schema = database
    for _ in range(2):
        reports = pg.load_and_verify(conn, *small_batch, schema)
        assert reports["integrity"][1] == [(3, 3, 3, 2, 32, 3, 3, 0)]
        assert reports["line_reconciliation"][1] == [(0,)]
    with conn.cursor() as cur:
        cur.execute("SELECT customer_city, region_name, customer_segment FROM vw_sales_metrics "
                    "WHERE customer_id = 'C9001' ORDER BY calendar_date")
        assert cur.fetchall() == [("Delhi", "North", "Consumer"), ("Pune", "West", "Corporate")]
    pg.export_reports(reports, tmp_path)
    with (tmp_path / "monthly_sales.csv").open() as stream:
        jan, feb, mar = list(csv.DictReader(stream))
    assert jan["mom_pct"] == "" and feb["mom_pct"] == "-100.00" and mar["mom_pct"] == ""
    assert D(feb["net_sales"]) == 0


@pytest.mark.parametrize("statement,error", [
    ("INSERT INTO fact_sales SELECT * FROM fact_sales LIMIT 1", psycopg2.errors.UniqueViolation),
    ("UPDATE fact_sales SET product_id='P999'", psycopg2.errors.ForeignKeyViolation),
    ("DELETE FROM dim_location", psycopg2.errors.ForeignKeyViolation),
    ("UPDATE fact_sales SET quantity=0", psycopg2.errors.CheckViolation),
    ("UPDATE fact_sales SET discount_pct=0.51", psycopg2.errors.CheckViolation),
])
def test_constraints_enforced(database, small_batch, statement, error):
    conn, schema = database
    pg.load_and_verify(conn, *small_batch, schema)
    with pytest.raises(error), conn, conn.cursor() as cur:
        cur.execute(statement)


def test_post_refresh_mismatch_rolls_back_entire_batch(database, small_batch):
    conn, schema = database
    path, expected = small_batch
    pg.load_and_verify(conn, path, expected, schema)
    path.write_text(path.read_text().replace("Delhi", "Jaipur"))
    with pytest.raises(ValueError, match="KPI"):
        pg.load_and_verify(conn, path, {**expected, "units": 99}, schema)
    with conn.cursor() as cur:
        cur.execute("SELECT city FROM stg_retail_sales WHERE transaction_id='T900001'")
        assert cur.fetchone() == ("Delhi",)
        cur.execute("SELECT customer_city FROM vw_sales_metrics WHERE transaction_id='T900001'")
        assert cur.fetchone() == ("Delhi",)


def test_tampered_line_even_if_aggregate_is_unchanged(database, small_batch):
    path, expected = small_batch
    path.write_text(path.read_text().replace("225.45", "225.46").replace("375.75,240", "375.74,240"))
    with pytest.raises(ValueError, match="Line"):
        pg.load_and_verify(database[0], path, expected, database[1])


def test_product_identity_conflict_aborts_load(database, small_batch):
    path, expected = small_batch
    path.write_text(path.read_text().replace("Desk Lamp", "Chair", 1))
    with pytest.raises(psycopg2.errors.UniqueViolation):
        pg.load_and_verify(database[0], path, expected, database[1])


def test_copy_rejects_wrong_order(database, small_batch):
    path, expected = small_batch
    path.write_text(path.read_text().replace("region,city", "city,region"))
    with pytest.raises(ValueError, match="header"):
        pg.load_and_verify(database[0], path, expected, database[1])


def test_exact_tie_rounding_in_postgres(database, line, tmp_path):
    from scripts.etl_retail_sales import run_pipeline
    source = tmp_path / "tiny.csv"
    line.assign(quantity="1", unit_price="0.05", unit_cost="0.03", discount_pct="0.50").to_csv(source, index=False)
    expected = run_pipeline(source, tmp_path)["metrics"]
    result = pg.load_and_verify(database[0], tmp_path / "retail_sales_clean.csv", expected, database[1])
    assert result["kpi_summary"][1][0][4:8] == (D(".03"), D(".02"), D(".03"), D("-.01"))


def test_sample_sql_matches_reference_and_filtered_kpis(database, sample):
    conn, schema = database
    reports = pg.load_and_verify(conn, pg.DATA / "retail_sales_clean.csv",
                                 json.loads((pg.DATA / "demo_metrics.json").read_text()), schema)
    assert reports["integrity"][1] == [(1600, 1600, 1600, 30, 365, 728, 15, 0)]
    assert reports["order_quality"][1] == [(468, 468, 466)]
    assert reports["product_rankings"][1][0][1] == "Office Chair"
    for name, (columns, rows) in reports.items():
        if "net_sales" in columns:
            assert sum(row[columns.index("net_sales")] for row in rows) == D("6948735.24"), name
    for field, name, group in [
        ("category", "category_performance", "category"), ("customer_segment", "customer_segments", "customer_segment"),
        ("region_name", "regional_performance", "region"), ("customer_city", "city_sales", "city"),
        ("product_id", "product_rankings", "product_id")
    ]:
        cols, rows = reports[name]
        actual = {r[cols.index(field)]: r[cols.index("net_sales")] for r in rows}
        assert actual == sample.groupby(group).net_sales.sum().to_dict()
    with conn.cursor() as cur:
        cur.execute("SELECT sum(net_sales), sum(gross_profit), sum(quantity) FROM vw_sales_metrics "
                    "WHERE region_name='North' AND category='Electronics'")
        assert cur.fetchone() == (D("486010.79"), D("166830.79"), 213)


def test_cli_schema_and_export_in_disposable_schema(database, tmp_path, monkeypatch):
    conn, schema = database
    monkeypatch.setattr(pg, "DB_SCHEMA", schema)
    monkeypatch.setattr(pg, "ROOT", tmp_path)
    monkeypatch.setenv("PGDATABASE", "retail_portfolio")
    monkeypatch.setattr(pg.psycopg2, "connect", lambda **kwargs: conn)
    monkeypatch.setattr(pg, "closing", nullcontext)
    original = pg.export_reports
    monkeypatch.setattr(pg, "export_reports", lambda results, target: original(results, tmp_path))
    monkeypatch.setattr(sys, "argv", ["loader", "--schema-only"])
    pg.main()
    assert not list(tmp_path.glob("*.csv"))
    monkeypatch.setattr(sys, "argv", ["loader"])
    pg.main()
    assert (tmp_path / "line_reconciliation.csv").read_text().splitlines() == ["mismatched_lines", "0"]
