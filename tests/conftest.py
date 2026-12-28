"""Read-only sample inputs and disposable data stores."""
import os
from pathlib import Path
from uuid import uuid4

import psycopg2
import pytest
from psycopg2 import sql

from scripts import etl_retail_sales as etl

MIXED = Path(__file__).parent / "fixtures/mixed.csv"


@pytest.fixture
def mixed():
    return etl.load_raw_data(MIXED)


@pytest.fixture
def line(mixed):
    return mixed.iloc[[0]].copy()


@pytest.fixture(scope="session")
def sample():
    raw = etl.load_raw_data(etl.INPUT)
    clean, rejected = etl.clean_and_transform(raw)
    assert rejected.empty
    return clean


@pytest.fixture
def small_batch(tmp_path):
    report = etl.run_pipeline(MIXED, tmp_path)
    return tmp_path / "retail_sales_clean.csv", report["metrics"]


@pytest.fixture
def database():
    dsn = os.environ.get("RETAIL_TEST_DSN")
    if not dsn:
        pytest.skip("Set RETAIL_TEST_DSN for disposable PostgreSQL tests")
    schema = "test_" + uuid4().hex
    try:
        conn = psycopg2.connect(dsn, connect_timeout=5)
    except psycopg2.Error:
        pytest.fail("Cannot connect to the configured test database", pytrace=False)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
            cur.execute(sql.SQL("SET search_path TO {}, pg_temp").format(sql.Identifier(schema)))
        try:
            yield conn, schema
        finally:
            conn.rollback()
            with conn, conn.cursor() as cur:
                cur.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
    finally:
        conn.close()
