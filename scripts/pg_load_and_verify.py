"""Load a complete demo snapshot into PostgreSQL and reconcile before commit."""
from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import re
from contextlib import closing
from pathlib import Path

import psycopg2
from dotenv import dotenv_values
from psycopg2 import sql
from psycopg2.extensions import connection, cursor

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
DATA = ROOT / "data/processed"
DB_SCHEMA = "retail_demo"
log = logging.getLogger(__name__)


def db_config() -> dict:
    """Read only this repository's configuration, with process-level overrides."""
    values = {**dotenv_values(ROOT / ".env", interpolate=False), **os.environ}
    if values.get("PGDATABASE") != "retail_portfolio":
        raise ValueError("Configure the dedicated retail_portfolio database")
    return {key: values.get(env) for key, env in (
        ("dbname", "PGDATABASE"), ("user", "PGUSER"), ("password", "PGPASSWORD"),
        ("host", "PGHOST"), ("port", "PGPORT")
    )}


def prepare_schema(cur: cursor, schema: str) -> dict[str, str]:
    """Limit writes to the demo schema or an explicitly generated test schema."""
    if schema != DB_SCHEMA and not re.fullmatch(r"test_[0-9a-f]{32}", schema):
        raise ValueError("Unsafe schema")
    name = sql.Identifier(schema)
    cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(name))
    cur.execute(sql.SQL("SET LOCAL search_path TO {}, pg_temp").format(name))
    cur.execute("SELECT current_schema()")
    if cur.fetchone()[0] != schema:
        raise ValueError("Cannot select target schema")
    script = (SQL / "postgresql_schema_and_queries.sql").read_text(encoding="utf8")
    ddl, *parts = script.split("-- report: ")
    cur.execute(ddl)
    return dict(block.split("\n", 1) for block in parts)


def read_reports(cur: cursor, queries: dict[str, str]) -> dict:
    results = {}
    for name, query in queries.items():
        cur.execute(query)
        columns = [column.name for column in cur.description]
        results[name] = (columns, cur.fetchall())
    return results


def verify(reports: dict, expected: dict) -> None:
    """Reject row-level discrepancies even if the differences cancel in aggregate."""
    columns, rows = reports["kpi_summary"]
    actual = dict(zip(columns, rows[0], strict=True))
    actual = json.loads(json.dumps(actual, default=str))
    if not actual["records"] or actual != expected:
        raise ValueError("KPI reconciliation failed")
    if reports["line_reconciliation"][1] != [(0,)]:
        raise ValueError("Line reconciliation failed")


def load_and_verify(conn: connection, csv_path: Path, expected: dict, schema: str = DB_SCHEMA) -> dict:
    """Refresh all six tables in one transaction. Return exportable results after commit."""
    with conn, conn.cursor() as cur:
        reports = prepare_schema(cur, schema)
        cur.execute("TRUNCATE stg_retail_sales")
        with csv_path.open(encoding="utf-8-sig", newline="") as source:
            cur.execute("SELECT * FROM stg_retail_sales LIMIT 0")
            if next(csv.reader(source), []) != [c.name for c in cur.description]:
                raise ValueError("Clean CSV header mismatch")
            source.seek(0)
            cur.copy_expert("COPY stg_retail_sales FROM STDIN WITH (FORMAT csv, HEADER true)", source)
        log.info("Staged %d records", cur.rowcount)
        cur.execute((SQL / "refresh.sql").read_text(encoding="utf8"))
        results = read_reports(cur, reports)
        verify(results, expected)
    return results


def export_reports(reports: dict, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, (columns, rows) in reports.items():
        with (directory / f"{name}.csv").open("w", encoding="utf8", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(columns)
            writer.writerows(rows)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema-only", action="store_true", help="Install the tables and view only")
    args = parser.parse_args()
    try:
        with closing(psycopg2.connect(**db_config(), connect_timeout=8)) as conn:
            if args.schema_only:
                with conn, conn.cursor() as cur:
                    prepare_schema(cur, DB_SCHEMA)
                log.info("Schema ready")
                return
            expected = json.loads((DATA / "demo_metrics.json").read_text(encoding="utf8"))
            reports = load_and_verify(conn, DATA / "retail_sales_clean.csv", expected, DB_SCHEMA)
            log.info("Committed reconciled snapshot")
            export_reports(reports, SQL / "outputs")
            log.info("Exported %d reports", len(reports))
    except psycopg2.Error as exc:
        parser.exit(1, f"Database operation failed ({exc.pgcode or 'connection'}). Check settings and inputs.\n")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Load or export failed: {exc}\n")


if __name__ == "__main__":
    main()
