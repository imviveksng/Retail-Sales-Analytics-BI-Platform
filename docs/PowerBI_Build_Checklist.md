# Power BI release checklist

## Evidence available

- [x] Inspected the [original overview](../dashboards/screenshots/executive_overview.png), page definitions, model, DAX, relationships and cached Sales data.
- [x] Reconciled the corrected SQL view with Python, including city, segment and monetary values.
- [x] Prepared the [DAX definitions](../dashboards/PowerBI_DAX_Measures.txt) and [build steps](PowerBI_Build_Guide_Detailed.md).

## Manual Desktop acceptance

- [ ] Connect to the dedicated demo database. Confirm the corrected schema and refresh both queries.
- [ ] Verify 365 unique dates, a single active Calendar → Sales relationship and numeric month sorting.
- [ ] Confirm fixed decimal amounts, ₹4,137.24 for T000001 and zero net and profit variance on individual lines.
- [ ] Replace the order card with Transaction Lines. Remove the legacy AOV measure and ambiguous Total Sales name.
- [ ] Complete Executive Overview and add Time Trends, Product & Category and Regional Performance.
- [ ] Test filtering, reset, cross-page sync, hierarchy drill, top/bottom ranking and blank prior month.
- [ ] Check all unfiltered and filtered targets in the guide. Refresh twice without row multiplication.
- [ ] Inspect readability at normal zoom. Check month labels, INR formats, contrast and consistent titles.
- [ ] Save a clean local PBIX, reopen, verify the connection and inspect privacy before sharing.
- [ ] Capture the four verified pages and update the README only when they exist.
