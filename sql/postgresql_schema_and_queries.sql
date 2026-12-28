-- Run in a dedicated schema. The loader runs the DDL first, then the reports after refresh.
CREATE TABLE IF NOT EXISTS stg_retail_sales (
    transaction_id text PRIMARY KEY CHECK (transaction_id ~ '^T[0-9]{6}$'),
    order_id text NOT NULL CHECK (order_id ~ '^O[0-9]{5}$'),
    order_date date NOT NULL,
    product_id text NOT NULL CHECK (product_id ~ '^P[0-9]{3}$'),
    product_name text NOT NULL CHECK (btrim(product_name) <> ''),
    category text NOT NULL CHECK (btrim(category) <> ''),
    subcategory text NOT NULL CHECK (btrim(subcategory) <> ''),
    brand text NOT NULL CHECK (btrim(brand) <> ''),
    customer_id text NOT NULL CHECK (customer_id ~ '^C[0-9]{4}$'),
    customer_segment text NOT NULL CHECK (btrim(customer_segment) <> ''),
    region text NOT NULL CHECK (btrim(region) <> ''),
    city text NOT NULL CHECK (btrim(city) <> ''),
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price >= 0),
    unit_cost numeric(12,2) NOT NULL CHECK (unit_cost >= 0),
    discount_pct numeric(5,4) NOT NULL CHECK (discount_pct BETWEEN 0 AND 0.50),
    gross_sales numeric(22,2) NOT NULL,
    discount_amount numeric(22,2) NOT NULL,
    net_sales numeric(22,2) NOT NULL,
    total_cost numeric(22,2) NOT NULL,
    gross_profit numeric(22,2) NOT NULL,
    date_key integer NOT NULL CHECK (date_key = to_char(order_date, 'YYYYMMDD')::int)
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_key integer PRIMARY KEY,
    calendar_date date UNIQUE NOT NULL,
    year smallint NOT NULL,
    quarter smallint NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month_num smallint NOT NULL CHECK (month_num BETWEEN 1 AND 12),
    month_name text NOT NULL,
    CHECK (date_key = to_char(calendar_date, 'YYYYMMDD')::int)
);
CREATE TABLE IF NOT EXISTS dim_product (
    product_id text PRIMARY KEY,
    product_name text NOT NULL,
    category text NOT NULL,
    subcategory text NOT NULL,
    brand text NOT NULL
);
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id text NOT NULL,
    customer_segment text NOT NULL,
    UNIQUE (customer_id, customer_segment)
);
CREATE TABLE IF NOT EXISTS dim_location (
    location_key integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    region_name text NOT NULL,
    customer_city text NOT NULL,
    UNIQUE (region_name, customer_city)
);
CREATE TABLE IF NOT EXISTS fact_sales (
    transaction_id text PRIMARY KEY,
    order_id text NOT NULL,
    date_key integer NOT NULL REFERENCES dim_date,
    product_id text NOT NULL REFERENCES dim_product,
    customer_key integer NOT NULL REFERENCES dim_customer,
    location_key integer NOT NULL REFERENCES dim_location,
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price >= 0),
    unit_cost numeric(12,2) NOT NULL CHECK (unit_cost >= 0),
    discount_pct numeric(5,4) NOT NULL CHECK (discount_pct BETWEEN 0 AND 0.50)
);
CREATE INDEX IF NOT EXISTS sales_date_idx ON fact_sales(date_key);
CREATE INDEX IF NOT EXISTS sales_product_idx ON fact_sales(product_id);
CREATE INDEX IF NOT EXISTS sales_customer_idx ON fact_sales(customer_key);
CREATE INDEX IF NOT EXISTS sales_location_idx ON fact_sales(location_key);

CREATE OR REPLACE VIEW vw_sales_metrics AS
WITH lines AS (
    SELECT f.*, quantity * unit_price AS gross_sales,
           round(quantity * unit_price * discount_pct, 2) AS discount_amount,
           quantity * unit_cost AS total_cost
    FROM fact_sales f
)
SELECT f.transaction_id, f.order_id, d.calendar_date, d.year, d.quarter, d.month_num, d.month_name,
       p.product_id, p.product_name, p.category, p.subcategory, p.brand,
       c.customer_id, c.customer_segment, l.region_name, l.customer_city,
       f.quantity, f.unit_price, f.unit_cost, f.discount_pct, f.gross_sales, f.discount_amount,
       f.gross_sales - f.discount_amount AS net_sales, f.total_cost,
       f.gross_sales - f.discount_amount - f.total_cost AS gross_profit
FROM lines f
JOIN dim_date d USING (date_key)
JOIN dim_product p USING (product_id)
JOIN dim_customer c USING (customer_key)
JOIN dim_location l USING (location_key);

-- report: kpi_summary
SELECT count(*) AS records, count(DISTINCT order_id) AS distinct_order_ids,
       sum(quantity) AS units, sum(gross_sales) AS gross_sales,
       sum(discount_amount) AS discount_amount, sum(net_sales) AS net_sales,
       sum(total_cost) AS total_cost, sum(gross_profit) AS gross_profit,
       round(100 * sum(gross_profit) / nullif(sum(net_sales), 0), 2) AS gross_margin_pct,
       round(avg(net_sales), 2) AS avg_net_per_line,
       min(calendar_date) AS date_start, max(calendar_date) AS date_end
FROM vw_sales_metrics;

-- report: monthly_sales
WITH months AS (
    SELECT date_trunc('month', d.calendar_date)::date AS month_start,
           coalesce(sum(v.net_sales), 0) AS net_sales,
           coalesce(sum(v.gross_profit), 0) AS gross_profit,
           coalesce(sum(v.quantity), 0) AS units
    FROM dim_date d LEFT JOIN vw_sales_metrics v USING (calendar_date)
    GROUP BY 1
), trend AS (
    SELECT *, lag(net_sales) OVER (ORDER BY month_start) AS prior_sales FROM months
)
SELECT *, round(100 * (net_sales - prior_sales) / nullif(prior_sales, 0), 2) AS mom_pct
FROM trend ORDER BY month_start;

-- report: quarterly_sales
SELECT year, quarter, sum(net_sales) AS net_sales, sum(gross_profit) AS gross_profit,
       sum(quantity) AS units
FROM vw_sales_metrics GROUP BY year, quarter ORDER BY year, quarter;

-- report: category_performance
SELECT category, sum(net_sales) AS net_sales, sum(gross_profit) AS gross_profit,
       sum(quantity) AS units,
       round(100 * sum(gross_profit) / nullif(sum(net_sales), 0), 2) AS margin_pct,
       round(100 * sum(net_sales) / nullif(sum(sum(net_sales)) OVER (), 0), 2) AS share_pct,
       rank() OVER (ORDER BY sum(gross_profit) DESC) AS profit_rank
FROM vw_sales_metrics GROUP BY category ORDER BY net_sales DESC, category;

-- report: subcategory_performance
SELECT category, subcategory, sum(net_sales) AS net_sales, sum(gross_profit) AS gross_profit,
       sum(quantity) AS units
FROM vw_sales_metrics GROUP BY category, subcategory ORDER BY category, net_sales DESC, subcategory;

-- report: product_rankings
WITH products AS (
    SELECT product_id, product_name, category, sum(net_sales) AS net_sales,
           sum(gross_profit) AS gross_profit, sum(quantity) AS units
    FROM vw_sales_metrics GROUP BY product_id, product_name, category
)
SELECT *, round(100 * gross_profit / nullif(net_sales, 0), 2) AS margin_pct,
       round(100 * net_sales / nullif(sum(net_sales) OVER (), 0), 2) AS share_pct,
       dense_rank() OVER (ORDER BY net_sales DESC) AS sales_rank,
       dense_rank() OVER (ORDER BY net_sales) AS lowest_sales_rank,
       rank() OVER (ORDER BY units DESC) AS volume_rank,
       row_number() OVER (PARTITION BY category ORDER BY gross_profit DESC, product_id) AS category_profit_position
FROM products ORDER BY sales_rank, product_id;

-- report: regional_performance
SELECT region_name, sum(net_sales) AS net_sales, sum(gross_profit) AS gross_profit,
       sum(quantity) AS units,
       round(100 * sum(gross_profit) / nullif(sum(net_sales), 0), 2) AS margin_pct
FROM vw_sales_metrics GROUP BY region_name ORDER BY net_sales DESC, region_name;

-- report: city_sales
SELECT region_name, customer_city, sum(net_sales) AS net_sales, sum(gross_profit) AS gross_profit,
       sum(quantity) AS units
FROM vw_sales_metrics GROUP BY region_name, customer_city ORDER BY net_sales DESC, region_name, customer_city;

-- report: customer_segments
SELECT customer_segment, sum(net_sales) AS net_sales, sum(gross_profit) AS gross_profit,
       sum(quantity) AS units, count(DISTINCT customer_id) AS customer_ids
FROM vw_sales_metrics GROUP BY customer_segment ORDER BY net_sales DESC, customer_segment;

-- report: discount_analysis
SELECT discount_pct, CASE WHEN discount_pct = 0 THEN 'Full price'
                          WHEN discount_pct <= 0.10 THEN 'Up to 10%' ELSE 'Over 10%' END AS band,
       count(*) AS lines, sum(discount_amount) AS discount_amount, sum(net_sales) AS net_sales,
       sum(gross_profit) AS gross_profit,
       round(100 * sum(gross_profit) / nullif(sum(net_sales), 0), 2) AS margin_pct
FROM vw_sales_metrics GROUP BY discount_pct ORDER BY discount_pct;

-- report: order_quality
WITH reused AS (
    SELECT order_id, count(DISTINCT customer_id) AS customers, count(DISTINCT calendar_date) AS dates
    FROM vw_sales_metrics GROUP BY order_id HAVING count(*) > 1
)
SELECT count(*) AS reused_ids, count(*) FILTER (WHERE customers > 1) AS multiple_customers,
       count(*) FILTER (WHERE dates > 1) AS multiple_dates FROM reused;

-- report: integrity
SELECT (SELECT count(*) FROM stg_retail_sales) AS staged,
       (SELECT count(*) FROM fact_sales) AS facts,
       (SELECT count(*) FROM vw_sales_metrics) AS view_rows,
       (SELECT count(*) FROM dim_product) AS products,
       (SELECT count(*) FROM dim_date) AS calendar_days,
       (SELECT count(*) FROM dim_customer) AS customer_profiles,
       (SELECT count(*) FROM dim_location) AS locations,
       (SELECT count(*) FROM fact_sales f LEFT JOIN vw_sales_metrics v USING (transaction_id)
        WHERE v.transaction_id IS NULL) AS orphan_facts;

-- report: line_reconciliation
SELECT count(*) AS mismatched_lines
FROM stg_retail_sales s FULL JOIN vw_sales_metrics v USING (transaction_id)
WHERE s.transaction_id IS NULL OR v.transaction_id IS NULL OR
      (s.order_id, s.order_date, s.product_id, s.product_name, s.category, s.subcategory,
       s.brand, s.customer_id, s.customer_segment, s.region, s.city, s.quantity, s.unit_price,
       s.unit_cost, s.discount_pct, s.gross_sales, s.discount_amount, s.net_sales, s.total_cost, s.gross_profit)
      IS DISTINCT FROM
      (v.order_id, v.calendar_date, v.product_id, v.product_name, v.category, v.subcategory,
       v.brand, v.customer_id, v.customer_segment, v.region_name, v.customer_city, v.quantity, v.unit_price,
       v.unit_cost, v.discount_pct, v.gross_sales, v.discount_amount, v.net_sales, v.total_cost, v.gross_profit);
