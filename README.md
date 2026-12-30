# Retail Sales Analytics & Business Intelligence Platform

****Home generated ₹31,290.63 more gross profit than Furniture despite ₹275,019.37 less revenue.** Gross margin explains the reversal. Home earned 33.15% on sales, compared with 26.47% for Furniture. The next question is which Furniture discounts delivered enough extra volume to cover the lower margin.

This case study uses 1,600 simulated retail transaction lines from 2025. Python checks the input and calculates amounts to the paise. PostgreSQL independently calculates those amounts in a star schema and exports 13 reports. The Power BI project contains an executive overview and a product and margin analysis.

[Business findings](docs/business_insights.md) · [SQL reports](sql/outputs/) · [Power BI project](dashboards/Retail/) · [Run the pipeline](#installation-and-setup) · [Tests](tests/README.md)

## Explore the analysis

- **Without installing software**, compare the [category results](sql/outputs/category_performance.csv), [product rankings](sql/outputs/product_rankings.csv) and [monthly trends](sql/outputs/monthly_sales.csv).
- **In Power BI Desktop**, download the repository, extract it and open `dashboards/Retail/Retail.pbip`. Select **Refresh** to load the embedded sample. Use the [checklist](docs/PowerBI_Build_Checklist.md) to verify the report. Desktop validation is pending.
- **For a database refresh**, run the pipeline and use the [PostgreSQL connection instructions](docs/PowerBI_Build_Guide_Detailed.md). The portable project uses a fixed snapshot until you switch its source.

The original `power_bi.pbix` and [preview](dashboards/screenshots/executive_overview.png) show an earlier model. Its cache understates sales by ₹165.24 and counts 882 order codes. Of these, 468 identify more than one customer. The analysis below uses verified transaction lines.

## Verified performance

| 1 January – 31 December 2025 | Result |
|---|---:|
| Transaction lines / units sold | 1,600 / 3,402 |
| Gross sales | ₹7,626,798.00 |
| Discounts | ₹678,062.76 |
| **Net sales** | **₹6,948,735.24** |
| Cost of goods sold | ₹4,627,660.00 |
| **Gross profit** | **₹2,321,075.24** |
| Weighted gross margin | 33.40% |
| Average net sales per transaction line | ₹4,342.96 |
| Distinct order IDs, for diagnostics | 882 |

[Python run](data/processed/quality_report.json) · [PostgreSQL summary](sql/outputs/kpi_summary.csv) · [Line reconciliation](sql/outputs/line_reconciliation.csv)

## Business findings

| Finding | Decision to investigate |
|---|---|
| [Electronics](sql/outputs/category_performance.csv) leads revenue at ₹2.22M and gross profit at ₹767,163.81. Stationery has the highest margin at 52.64% but only 1.70% of sales. | Protect high-contribution products and check fulfilment costs before expanding low-value lines. |
| Furniture has the lowest margin at 26.47%. [Office Chair](sql/outputs/product_rankings.csv) leads revenue while Smart Watch leads volume at 163 units. The top five products account for 52.41% of sales. | Track stock risk by both sales exposure and volume. Review Furniture discounts by product. |
| [Central](sql/outputs/regional_performance.csv) leads at ₹1.51M. South trails at ₹1.29M despite selling only 18 fewer units. | Compare selling prices and category mix before changing sales targets. |
| [January](sql/outputs/monthly_sales.csv) peaks at ₹771,716.74 and September bottoms at ₹460,626.10. | Investigate monthly mix and obtain multiple years before forecasting seasonality. |
| [Full-price lines](sql/outputs/discount_analysis.csv) earn a 39.39% margin versus 23.62% at 20% off. | Test whether extra volume covers the lost profit. Product mix also differs across groups. |

[Read the analysis and break-even example](docs/business_insights.md)

## Architecture and tools

![CSV validation, transaction-safe warehouse refresh and reporting outputs](docs/diagrams/system_architecture.png)

| Technology | Role |
|---|---|
| Python 3.12, Pandas, Decimal | CSV validation, cleaning, rejection reasons, exact monetary arithmetic and quality reports |
| PostgreSQL 18, SQL, psycopg2 | Client-side COPY, dimensional modelling, constraints, analytical view and 13 CSV reports |
| Power BI Desktop, Power Query, DAX | Two-page project, embedded sample and optional PostgreSQL source |
| pytest, pytest-cov | Isolated fixtures, financial controls, database integration tests and Python statement coverage |

### ETL workflow

1. The [ETL script](scripts/etl_retail_sales.py) checks the CSV structure and 16 source fields. It keeps the first valid transaction ID, rejects invalid lines with a reason and normalises labels.
2. Decimal arithmetic rounds each discount half up to paise. Net sales equal gross less that rounded discount. The sample run checks [fixed controls](data/processed/demo_metrics.json) before publishing files. The reference stays unchanged.
3. The [loader](scripts/pg_load_and_verify.py) copies the clean CSV to staging and runs a [full refresh](sql/refresh.sql) within one transaction. The view recomputes line values from quantity, prices, cost and discount.
4. The loader compares every staged row to the view and checks aggregate KPIs against the reference. A mismatch rolls back the database transaction. CSV report export runs after commit.

### Data model and dictionary

![PostgreSQL fact_sales and its four one-to-many dimension relationships](docs/diagrams/star_schema_er.png)

`fact_sales` has one row per `transaction_id`. Four indexed foreign keys point to a continuous date dimension, products, customer and segment pairs, and region and city pairs. The view `retail_demo.vw_sales_metrics` exposes readable labels with the financial measures. The [data dictionary](docs/data_dictionary.md) defines the identifiers, source types, calculation rules and null handling.

**Why the model changed** — 340 of 359 customer IDs have several cities, regions or segments. Joining every line to a customer's latest attributes produced 75 region/city combinations from 15 observed pairs in the sample. The revised model retains the pair recorded on each sale. The 728 customer profiles are not distinct people.

## SQL analytics

Run these excerpts from the [SQL file](sql/postgresql_schema_and_queries.sql) with `SET search_path TO retail_demo;` after loading. The full set includes month-over-month growth with `LAG`, rankings with tie handling, revenue share, discount analysis and integrity controls.

<details>
<summary>Which regions turn revenue into gross profit?</summary>

Divide total profit by total sales to weight each rupee equally. A zero denominator produces NULL.

```sql
SELECT region_name, sum(net_sales) AS net_sales, sum(gross_profit) AS gross_profit,
       sum(quantity) AS units,
       round(100 * sum(gross_profit) / nullif(sum(net_sales), 0), 2) AS margin_pct
FROM vw_sales_metrics GROUP BY region_name ORDER BY net_sales DESC, region_name;
```

</details>

<details>
<summary>Can an order ID identify a single order?</summary>

```sql
WITH reused AS (
    SELECT order_id, count(DISTINCT customer_id) AS customers, count(DISTINCT calendar_date) AS dates
    FROM vw_sales_metrics GROUP BY order_id HAVING count(*) > 1
)
SELECT count(*) AS reused_ids, count(*) FILTER (WHERE customers > 1) AS multiple_customers,
       count(*) FILTER (WHERE dates > 1) AS multiple_dates FROM reused;
```

[All 468 reused labels](sql/outputs/order_quality.csv) cross customers. Of those, 466 also cross dates. An average over the 882 labels would combine unrelated sales. The reported average instead divides by 1,600 unique lines.

</details>

## Power BI and DAX

The [report project](dashboards/Retail/) uses a date table, transaction-level geography and fixed decimal currency fields. The overview tracks monthly, category and regional results. The second page compares sales by product, margin across discount rates and sales per line. Each page has its own filters. The [measure file](dashboards/PowerBI_DAX_Measures.txt) contains the definitions, including these three.

```dax
Total Net Sales = SUM(Sales[net_sales])

Gross Margin % = DIVIDE([Total Gross Profit], [Total Net Sales])

Average Net Sales per Line = DIVIDE([Total Net Sales], [Transaction Lines])
```

Use fixed decimal amounts. With North and Electronics selected, the expected net sales are ₹486,010.79 for 213 units. Desktop refresh, DAX results and slicer interactions still need the [manual checks](docs/PowerBI_Build_Checklist.md).

## Data quality and automated testing

**76 tests passed, including 13 PostgreSQL integration tests.** A repeat run with Python 3.12.16 and PostgreSQL 16.2 regenerated all 13 reports and matched the reference KPI summary. The tests exercise joins, constraints, repeat loading, transaction rollback and line reconciliation. Python statement coverage reached **97.96%** (240 of 245 statements). The suite includes independent checks in integer paise, invalid fixtures and a 10,000-line smoke test. These tests cover the pipeline and database. Power BI uses a separate [Desktop checklist](docs/PowerBI_Build_Checklist.md).

The sample produced zero rejected rows, [zero orphan facts](sql/outputs/integrity.csv) and zero line mismatches. These checks cannot establish whether an order label represents a real basket. See [test setup and scope](tests/README.md).

## Installation and setup

### Run locally without PostgreSQL

Use Python 3.12 and PowerShell. If you already downloaded the source, open the directory containing `pytest.ini` and skip the first two commands.

```powershell
git clone https://github.com/imviveksng/Retail-Sales-Analytics-BI-Platform.git
Set-Location Retail-Sales-Analytics-BI-Platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python scripts/etl_retail_sales.py
python -m pytest -m "not integration" -q
```

Expect **1,600 accepted lines, zero rejected and ₹6,948,735.24 net sales**. The local test command runs 63 tests and deselects the 13 integration tests. Compare the [quality report](data/processed/quality_report.json) with the [fixed sample reference](data/processed/demo_metrics.json).

For runtime only, use `requirements.txt`. The ETL and local unit tests work without a database. To inspect the mixed fixture separately, run `python scripts/etl_retail_sales.py --input tests/fixtures/mixed.csv --output-dir private/demo`.

### PostgreSQL

Start PostgreSQL and make sure `createdb` and `psql` are on PATH. Use a **new, dedicated database**. Replace `your_local_role` with a local role permitted to create a database and schema. Run the creation and configuration steps once.

```powershell
createdb -h 127.0.0.1 -U your_local_role retail_portfolio
Copy-Item .env.example .env
notepad .env
```

Enter the matching local connection values in `.env`, keeping `PGDATABASE=retail_portfolio`. Process environment settings take priority. Use a separate role if appropriate. Keep local settings private. The loader refreshes the six tables in the `retail_demo` schema on each load.

```powershell
python scripts/pg_load_and_verify.py --schema-only
python scripts/pg_load_and_verify.py
psql -h 127.0.0.1 -U your_local_role -d retail_portfolio -c "SELECT count(*), sum(net_sales) FROM retail_demo.vw_sales_metrics"
```

`--schema-only` executes the DDL in the SQL file. The full load also installs the schema when needed. The SQL check should return a count of 1,600 and a sum of ₹6,948,735.24. Review the [integrity counts](sql/outputs/integrity.csv) and [line reconciliation](sql/outputs/line_reconciliation.csv).

### Run the full test suite

To run all 76 cases, configure the separate `RETAIL_TEST_DSN` as described in the [test guide](tests/README.md). Without it, 13 integration cases skip.

```powershell
python -m pytest -ra --cov=scripts --cov-report=term-missing
```

### View the dashboard

Keep the `Retail.Report` and `Retail.SemanticModel` folders alongside the project file. From the repository root on Windows with Power BI Desktop installed, open the project and select **Refresh**.

```powershell
Invoke-Item .\dashboards\Retail\Retail.pbip
```

The [Power BI guide](docs/PowerBI_Build_Guide_Detailed.md) includes database connection instructions and results to check before sharing.

<details>
<summary>Repository structure</summary>

```text
Retail-Sales-Analytics-BI-Platform/
├── README.md, .gitignore, .gitattributes, .env.example
├── requirements.txt, requirements-dev.txt, pytest.ini
├── data/
│   ├── raw/retail_sales_sample.csv
│   └── processed/
│       ├── retail_sales_clean.csv, retail_sales_rejected.csv
│       └── demo_metrics.json, quality_report.json
├── scripts/
│   ├── etl_retail_sales.py
│   └── pg_load_and_verify.py
├── sql/
│   ├── postgresql_schema_and_queries.sql, refresh.sql
│   └── outputs/                         # 13 CSV reports
├── dashboards/
│   ├── Retail/                              # Portable Power BI project
│   ├── Sales.pq, Calendar.pq                 # Optional PostgreSQL sources
│   ├── PowerBI_DAX_Measures.txt
│   └── screenshots/executive_overview.png
├── docs/
│   ├── data_dictionary.md, business_insights.md
│   ├── PowerBI_Build_Guide_Detailed.md, PowerBI_Build_Checklist.md
│   └── diagrams/
│       ├── system_architecture.png
│       └── star_schema_er.png
└── tests/
    ├── README.md, conftest.py
    ├── test_data_quality.py, test_schema_validation.py
    ├── test_etl_pipeline.py, test_financial_calculations.py
    ├── test_business_rules.py, test_edge_cases.py
    ├── test_database_integrity.py, test_kpi_reconciliation.py
    └── fixtures/mixed.csv
```

</details>

## Limitations and next steps

The sample spans one synthetic year. It supports descriptive comparisons, with no basis for causal promotion effects, real customer behaviour or year-over-year forecasts. Gross profit excludes operating expenses. This is a local full refresh with manual Power BI validation.

Next steps are to validate the project in Power BI Desktop, capture updated screenshots and automate the database tests in CI.

## Author

**Vivek Kumar Singh** · [GitHub](https://github.com/imviveksng) · [LinkedIn](https://www.linkedin.com/in/vivek-kumar-singh-2b41bb229/)
