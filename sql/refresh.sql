-- After COPY, rebuild the demo snapshot in the caller's transaction.
-- No CASCADE. Any conflicting product definitions fail the dimension PK.
TRUNCATE fact_sales, dim_product, dim_date, dim_customer, dim_location RESTART IDENTITY;

INSERT INTO dim_product (product_id, product_name, category, subcategory, brand)
SELECT DISTINCT product_id, product_name, category, subcategory, brand FROM stg_retail_sales;

INSERT INTO dim_customer (customer_id, customer_segment)
SELECT DISTINCT customer_id, customer_segment FROM stg_retail_sales ORDER BY 1, 2;

INSERT INTO dim_location (region_name, customer_city)
SELECT DISTINCT region, city FROM stg_retail_sales ORDER BY 1, 2;

WITH bounds AS (
    SELECT min(order_date) AS first_day, max(order_date) AS last_day FROM stg_retail_sales
), days AS (
    SELECT first_day + generate_series(0, last_day - first_day) AS day FROM bounds
)
INSERT INTO dim_date (date_key, calendar_date, year, quarter, month_num, month_name)
SELECT to_char(day, 'YYYYMMDD')::int, day, extract(year FROM day), extract(quarter FROM day),
       extract(month FROM day), to_char(day, 'FMMonth') FROM days;

INSERT INTO fact_sales (transaction_id, order_id, date_key, product_id, customer_key,
                        location_key, quantity, unit_price, unit_cost, discount_pct)
SELECT s.transaction_id, s.order_id, s.date_key, s.product_id, c.customer_key,
       l.location_key, s.quantity, s.unit_price, s.unit_cost, s.discount_pct
FROM stg_retail_sales s
JOIN dim_customer c USING (customer_id, customer_segment)
JOIN dim_location l ON (l.region_name, l.customer_city) = (s.region, s.city);
