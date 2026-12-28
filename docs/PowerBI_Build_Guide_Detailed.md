# Power BI Desktop build guide

## What the preview proves

[The original Executive Overview](../dashboards/screenshots/executive_overview.png) shows a net sales card, a distinct ID card, a monthly line and a category chart. The saved report also defines profit, units and margin cards, a region chart and category and product slicers. Only one report page exists. The other three pages below are build specifications. The image predates the corrected model.

The original cache stored whole-rupee net values on 1,212 lines that should carry paise. Its total was ₹6,948,570.00. At two decimal places in millions both versions display ₹6.95M. The original customer join also reassigned cities and segments. Rebuild from the verified view. The legacy PBIX is excluded. The measures below have SQL and Python targets and still need Desktop execution.

## 1. Import the corrected model

1. Complete [setup](../README.md#installation-and-setup) and check [integrity](../sql/outputs/integrity.csv). Expect 1,600 lines in each of staging, fact and view, and 365 calendar dates.
2. In a blank Power BI Desktop file, select **Get data → PostgreSQL database**. Use the host and port of the dedicated local instance and database `retail_portfolio`. Choose **Import**. Enter credentials in the connector prompt only.
3. In Navigator choose `retail_demo.vw_sales_metrics` and `retail_demo.dim_date`. Open **Transform data** and rename the queries `Sales` and `Calendar`. Avoid expanding related tables. Do not append the CSV or import the fact a second time.
4. Review the source and every type conversion step. Remove any whole-number conversion of money **before** setting the final type. A later decimal conversion cannot restore lost paise. Confirm `T000001` has net sales of 4,137.24 before closing Power Query.

| Fields | Type and use |
|---|---|
| Both `calendar_date` columns | Date, no time component |
| All IDs except the calendar key | Text, do not summarise |
| `quantity`, `date_key`, `year`, `quarter`, `month_num` | Whole number. Only quantity is additive |
| `unit_price`, `unit_cost`, `gross_sales`, `discount_amount`, `net_sales`, `total_cost`, `gross_profit` | Fixed decimal number. Display INR to two places |
| `discount_pct` | Fixed decimal number. Format as a percentage. The stored fraction 0.08 means 8% |
| Category, subcategory, product, brand, region, city, segment and month name | Text |

5. Apply changes. Turn off auto date/time for this file. Mark `Calendar` as the date table using `calendar_date`. Create one active, single-direction, one-to-many relationship from `Calendar[calendar_date]` to `Sales[calendar_date]`. Remove any duplicate automatic relationship. Sort `Calendar[month_name]` by `Calendar[month_num]`. Use the date table for every time axis and slicer. Hide redundant time labels in Sales.
6. Create the [DAX measures](../dashboards/PowerBI_DAX_Measures.txt) individually. Format monetary measures as INR, counts as whole numbers, and ratios as percentages with two decimals. Use **Display units → None** for validation. Never multiply the DAX margin by 100 when percentage formatting is active.

## 2. Build the report

Use a consistent 16:9 canvas, dark titles on white, blue for revenue and a second colour for profit. Label money in ₹ and avoid scaling units differently within a chart. Keep the slicer area aligned between pages. Give each visual a descriptive title and alt text.

| Page | Visuals, fields and interactions |
|---|---|
| Executive Overview | Cards for net sales, gross profit, gross margin, units and transaction lines. Monthly net sales line and category and region bars. Filter by category and product. Replace the old Order Count card. Keep distinct ID counts on a QA tooltip only. |
| Time Trends | Build a hierarchy with Calendar year, quarter, month name and date. Drill from quarter to month. Plot monthly sales, show quarterly totals and a matrix with previous month sales and MoM growth. Use whole, contiguous months for comparisons. Leave January growth blank. |
| Product & Category | Rank bars by net sales. Add category → subcategory → product drill-down, a matrix for gross profit and margin, and separate Top N and Bottom N visual filters on product by net sales. Check volume separately. Use category share in a category-only chart with product and subcategory filters cleared. |
| Regional Performance | Show region bars and a region → city matrix with sales, profit and units. Add a segment slicer and a segment distribution chart. Use the sale-time `region_name` and `customer_city`. A customer can appear in several segments. |

Set **Edit interactions** so slicers filter the intended cards and charts. Sync only slicers meant to apply across pages. Add a clear-filters bookmark, then test drill-down, drill-up and reset. Ensure short month labels fit by using a single axis level. In a multi-year model retain year on the axis. Compare like-for-like full months only. The SQL month series fills missing months with zero, whereas the DAX leaves an empty slice blank. All 12 sample months have sales.

## 3. Reconcile before saving

Use a temporary table visual with exact amounts and both variance measures. Require zero per line and in total. Summed variances can conceal offsetting errors. Compare an exported line-level table by transaction ID if the connector or column types change.

| Filter or test | Expected result |
|---|---|
| Clear all | 1,600 lines, 3,402 units, ₹6,948,735.24 net sales, ₹2,321,075.24 profit, 33.40% margin |
| Average per transaction line | ₹4,342.96 |
| Distinct IDs | 882 order labels, 359 customer labels. No average order value |
| Region North and category Electronics | ₹486,010.79 net, ₹166,830.79 profit, 213 units |
| Consumer | ₹4,529,465.09 net |
| January / February 2025 | ₹771,716.74 / ₹495,379.40, February growth −35.81% |
| Office Chair | ₹956,953.66 net, 117 units |
| City matrix | 15 region/city pairs |
| All data after two refreshes | Same line count and monetary values |

Save a new local file as `dashboards/Retail_Sales_BI.pbix`. Open it using **File → Open** or the conditional command in the README. Check refresh and interactions again. Capture only real, verified report pages, cropping out account details, data source dialogs and personal paths. Review the report's source settings, model cache and metadata before distributing any binary. The repository ignores PBIX files by default.
