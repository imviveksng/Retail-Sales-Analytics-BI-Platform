# Where sales and gross profit diverge

**Decision to investigate first** — Review Furniture promotions at product level. Furniture ranks second by revenue but third by profit. Home produces ₹31,290.63 more profit on ₹275,019.37 less revenue. The two Furniture products also account for 26.40% of all net sales, so blanket price changes would affect a large part of the sample.

This analysis covers 1,600 synthetic sale lines from 1 January to 31 December 2025. All amounts are INR. The [SQL summary](../sql/outputs/kpi_summary.csv) reconciles with [Python](../data/processed/quality_report.json). The figures illustrate how to investigate trading decisions. They do not establish real customer demand.

## Category economics

| Category | Net sales | Gross profit | Margin | Revenue share |
|---|---:|---:|---:|---:|
| Electronics | ₹2,220,883.81 | ₹767,163.81 | 34.54% | 31.96% |
| Furniture | ₹1,834,261.67 | ₹485,561.67 | 26.47% | 26.40% |
| Home | ₹1,559,242.30 | ₹516,852.30 | 33.15% | 22.44% |
| Fashion | ₹800,030.29 | ₹301,060.29 | 37.63% | 11.51% |
| Lifestyle | ₹415,935.91 | ₹188,115.91 | 45.23% | 5.99% |
| Stationery | ₹118,381.26 | ₹62,321.26 | 52.64% | 1.70% |

[Category rankings](../sql/outputs/category_performance.csv) place Electronics first in both revenue and profit. Monitor availability of its highest-value products. A high margin alone can mislead assortment decisions. Stationery has the highest margin but contributes the least profit. Check its contribution per shelf space or fulfilment cost before expanding the range. Furniture has the lowest margin. Compare its product costs and promotion mix with [subcategory performance](../sql/outputs/subcategory_performance.csv).

## Product concentration and volume

Office Chair leads net sales at ₹956,953.66 from 117 units. Study Table follows with ₹877,308.01. Smart Watch leads volume with 163 units and ranks third by sales. Together these products contribute 36.99% of net sales. Adding Air Fryer and Running Shoes brings the top five to **52.41%**, calculated from unrounded sales.

For purchasing, track units and lead times alongside revenue exposure. Ball Pen Set has the lowest net sales at ₹16,044.32, yet it sells 118 units, one more than Office Chair. Check its ₹9,554.32 gross profit against fulfilment costs before considering removal. See the [product rankings](../sql/outputs/product_rankings.csv).

## Discount sensitivity

The [discount report](../sql/outputs/discount_analysis.csv) shows a 39.39% gross margin across 380 full-price lines and 23.62% across 191 lines discounted by 20%. The 15.77 percentage point difference includes product mix. It does not measure how many extra units a promotion generated.

Consider one [Office Chair](../data/raw/retail_sales_sample.csv) priced at ₹8,999 with a unit cost of ₹6,100. At list price it earns ₹2,899 gross profit. At 20% off it earns ₹1,099.20. At that price, selling about **2.64 times as many units** would match the original gross profit, assuming unchanged unit cost and no extra costs. This is a break-even calculation, not a demand forecast. Compare matched stores or randomly assigned offers before making a pricing decision.

## Geography and customer segments

[Central](../sql/outputs/regional_performance.csv) leads with ₹1,506,851.04 versus ₹1,289,024.71 in South. Unit counts are closer at 699 and 681. Revenue per unit is about ₹2,156 versus ₹1,893. Compare product mix and price points before attributing the gap to demand. North earns the highest regional margin at 33.87%. Chandigarh leads the [15 city and region pairs](../sql/outputs/city_sales.csv) at ₹658,308.01. Compare city coverage and store counts before using totals to allocate resources.

[Consumer](../sql/outputs/customer_segments.csv) accounts for ₹4,529,465.09 or 65.18% of sales. Labels describe the transaction. The 340 Consumer, 228 Small Business and 160 Corporate ID counts overlap. Counting all three as separate customers would give 728 profiles for only 359 distinct IDs. Avoid lifetime value, migration or retention claims.

## Timing and seasonality

[January](../sql/outputs/monthly_sales.csv) is strongest at ₹771,716.74. February falls 35.81% from January. September is weakest at ₹460,626.10, followed by a 27.67% October recovery. December leads volume with 323 units despite lower revenue than January's 304 units generated. Compare monthly selling prices and category mix alongside volumes. [Q1](../sql/outputs/quarterly_sales.csv) leads net sales at ₹1,841,369.09 while Q4 leads volume with 921 units. One year cannot establish recurring seasonality.

## What can be trusted

- [All 1,600 lines reconcile](../sql/outputs/line_reconciliation.csv). ₹7,626,798.00 gross sales less ₹678,062.76 discounts gives ₹6,948,735.24 net sales. Subtracting ₹4,627,660.00 cost gives ₹2,321,075.24 gross profit. Dividing total profit by total net sales gives 33.40%. No operating expenses, tax or returns are modelled.
- [468 order IDs](../sql/outputs/order_quality.csv) cross customers, including O00663, used by six customers on six dates. The 882 distinct codes cannot support basket size or AOV. ₹4,342.96 is revenue per transaction line, with 1,600 lines as the denominator.
- The [quality profile](../data/processed/quality_report.json) shows 339 customer IDs with multiple cities, 329 with multiple regions and 276 with multiple segments. The star schema keeps each observed pair. Different labels may be a synthetic generation artefact.
- No rows failed the sample's technical checks. Synthetic negative fixtures test failure paths. A clean file can still contain ambiguous business identifiers.
