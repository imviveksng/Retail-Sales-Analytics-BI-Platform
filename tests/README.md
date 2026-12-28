# Test guide

Run from the project root with Python 3.12. Use a fresh virtual environment and install `requirements-dev.txt`. These commands use PowerShell.

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest --collect-only -q
python -m pytest -m "not integration" -q
python -m pytest -m smoke --durations=3 -q
```

## PostgreSQL checks

Use an empty, disposable database and a role allowed to create schemas there. The connection string is separate from `.env`. Never point the suite at a production database. The example uses local PostgreSQL authentication with a password prompt for `createdb` and a local libpq password file or already configured authentication for the test process. Substitute your local login for `your_local_role`.

```powershell
createdb -h 127.0.0.1 -U your_local_role retail_portfolio_test
$env:RETAIL_TEST_DSN = 'dbname=retail_portfolio_test host=127.0.0.1 port=5432 user=your_local_role'
python -m pytest -m integration -q
python -m pytest -ra --cov=scripts --cov-report=term-missing
Remove-Item Env:RETAIL_TEST_DSN
```

For password authentication without a local password file, set `$env:PGPASSWORD = Read-Host 'Test database password' -MaskInput` in PowerShell 7 before pytest. Remove the process variable with `Remove-Item Env:PGPASSWORD` afterwards. Avoid including passwords in a command, URL, file tracked by Git or pytest output.

Each integration case creates a random `test_` schema and drops only the schema it just created. The connection uses an isolated search path. The suite skips integration cases when the test DSN is absent and fails if a supplied connection is unusable. The CLI tests substitute temporary output paths. Only the manual loader command in the main README refreshes the dedicated demo schema.

## What the suite checks

| Module | Tests | Evidence |
|---|---:|---|
| [Source schema](test_schema_validation.py) | 12 | BOM, reordered fields, bad header, row width, encoding, quoting, configuration isolation and redacted connection failure |
| [Data quality](test_data_quality.py) | 24 | Null attribution, malformed IDs, numeric bounds, negative values, invalid dates and valid rows following bad ones |
| [ETL](test_etl_pipeline.py) | 8 | File generation, logging, repeatability, CLI guards and baseline protection |
| [Financials](test_financial_calculations.py) | 6 | Hand-calculated examples including half-paise ties, a loss, weighted margin and zero sales |
| [Business rules](test_business_rules.py) | 3 | Order collisions, customer attribute changes and conflicting duplicate IDs |
| [KPI reconciliation](test_kpi_reconciliation.py) | 6 | Independent integer-paise verification of every line, period and group totals, rankings and filtered targets |
| [Edge cases](test_edge_cases.py) | 4 | Null row, leap day, UTF-8 and a deterministic 10,000-line smoke test |
| [Database](test_database_integrity.py) | 13 | COPY, view, schema, FK/PK/check constraints, changed attributes, repeat loads, rollback, monthly gaps, exact SQL comparisons and CSV exports |

[The six-row fixture](fixtures/mixed.csv) contains three valid lines, a bad date, a zero quantity and a conflicting transaction. The accepted rows include a loss, a reused order ID, a customer in two segments and a gap in February. All test writes use temporary files or isolated schemas. The smoke case checks results at a larger size without an arbitrary timing threshold.

## Interpreting results

The reference run collected 76 tests. All 76 passed including the 13 database cases. Python statement coverage was 240/245 (97.96%, rounded to 98% by pytest-cov). Without the test DSN expect 63 passes and 13 skips on a successful run. Filtered runs deselect tests instead. SQL is exercised against a server. Coverage percentages refer to the two Python modules only. Desktop measures, interactions and refresh still need the [manual checklist](../docs/PowerBI_Build_Checklist.md).
