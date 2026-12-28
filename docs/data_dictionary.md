# Data dictionary

The source is a UTF-8 [synthetic CSV](../data/raw/retail_sales_sample.csv) with one sale line per `transaction_id`. The [clean extract](../data/processed/retail_sales_clean.csv) retains the 16 input columns and adds six fields. Column order can vary on input. Duplicate, missing and unexpected headers or malformed CSV structure fail the batch. All 22 staging fields are required.

## Source fields

Examples come from the first source row. Types describe the staging table after conversion.

| Column | PostgreSQL type | Meaning and constraints | Example |
|---|---|---|---|
| transaction_id | text, PK | T and six digits. First valid occurrence wins | T000001 |
| order_id | text | O and five digits. Non-unique label | O01117 |
| order_date | date | Real ISO YYYY-MM-DD date no later than the run date | 2025-01-13 |
| product_id | text | P and three digits. One product definition per batch | P021 |
| product_name | text | Product label | Power Bank |
| category | text | Reporting category, title case | Electronics |
| subcategory | text | Product subgroup within category | Accessories |
| brand | text | Brand spelling retained | ConnectX |
| customer_id | text | C and four digits. May occur in several segments | C0115 |
| customer_segment | text | Segment recorded at the sale, title case | Consumer |
| region | text | Transaction region, title case | North |
| city | text | Transaction city | Delhi |
| quantity | integer | 1 to 2,147,483,647 whole units | 3 |
| unit_price | numeric(12,2) | Non-negative INR per unit before discounts | 1499.00 |
| unit_cost | numeric(12,2) | Non-negative INR per unit | 850.00 |
| discount_pct | numeric(5,4) | Fraction in [0, 0.50] | 0.0800 |

Text is trimmed, whitespace runs collapse and ID letters are uppercased. Empty fields and NUL characters are invalid. Numbers use unsigned decimal notation, with up to ten integer digits for prices and costs, two fractional digits for cash inputs and four for discounts. Classification labels use the sample's conventions. ID patterns validate shape only. There is no external master data feed.

## Derived fields

| Column | Staging type | Rule | Example |
|---|---|---|---|
| gross_sales | numeric(22,2) | quantity × unit_price | 4497.00 |
| discount_amount | numeric(22,2) | gross_sales × discount_pct, rounded half up to paise | 359.76 |
| net_sales | numeric(22,2) | gross_sales − discount_amount | 4137.24 |
| total_cost | numeric(22,2) | quantity × unit_cost | 2550.00 |
| gross_profit | numeric(22,2) | net_sales − total_cost. Negative values allowed | 1587.24 |
| date_key | integer | YYYYMMDD as an integer | 20250113 |

PostgreSQL recalculates all five financial values from the fact inputs. For ₹0.05 at 50% off, discount rounds to ₹0.03 and net is ₹0.02. Rounding net separately would break the identity.

## Warehouse

| Object | Key, attributes and rules | Sample count |
|---|---|---:|
| stg_retail_sales | Clean CSV shape above, primary key transaction_id | 1,600 |
| dim_date | PK date_key. Unique calendar_date (date), year, quarter 1–4 and month_num 1–12 (smallint), month_name (text). Includes dates without sales | 365 |
| dim_product | PK product_id. product_name, category, subcategory, brand as non-null text | 30 |
| dim_customer | PK customer_key (integer identity). Unique pair of customer_id and customer_segment | 728 |
| dim_location | PK location_key (integer identity). Unique pair of region_name and customer_city from region and city | 15 |
| fact_sales | PK transaction_id. Non-null FKs date_key, product_id, customer_key and location_key. Also order_id, quantity, unit_price, unit_cost and discount_pct | 1,600 |
| vw_sales_metrics | One row per transaction. Exposes order_date as calendar_date, region as region_name and city as customer_city, plus date attributes, product fields, customer ID and segment, measures and line inputs | 1,600 |

Each dimension has a one-to-many relationship to the fact. Identity keys are batch-local. A customer profile represents an observed pair, without effective date intervals. Example date attributes for 13 January are 2025, quarter 1, month 1 and January. See the [ER diagram](diagrams/star_schema_er.png) and [DDL](../sql/postgresql_schema_and_queries.sql).

## Controls and KPIs

- `retail_sales_rejected.csv` preserves input columns with a text `rejection_reason`, for example `invalid quantity`. Only the first failing rule is reported. This sample has a header only.
- `quality_report.json` captures input, accepted and rejected counts, reasons, unique entities, changes by ID and run metrics. `demo_metrics.json` is the fixed, separately checked sample baseline. Amounts and percentages are decimal strings, dates are ISO strings, counts are integers and undefined ratios are null.
- Gross margin in the JSON and SQL outputs is 100 × total gross profit / total net sales. Revenue share uses the same convention with group and overall net sales. Power BI formats the unscaled ratio as a percentage.
- Average net per line is total net sales / line count. Distinct ID counts are non-additive. Gross profit excludes overheads, tax, shipping and any costs beyond the supplied unit cost.
