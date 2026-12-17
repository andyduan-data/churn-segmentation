-- 02_profile.sql: spending profiles on the clean table.

-- Spend by country (this dataset's nearest thing to a channel/region split).
CREATE OR REPLACE TABLE profile_country AS
SELECT country,
       COUNT(DISTINCT customer_id)                          AS customers,
       COUNT(DISTINCT invoice)                              AS orders,
       ROUND(SUM(revenue), 2)                               AS revenue,
       ROUND(SUM(revenue) / COUNT(DISTINCT invoice), 2)     AS avg_order_value,
       ROUND(100 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 2) AS pct_revenue
FROM transactions GROUP BY country ORDER BY revenue DESC;

-- Monthly revenue and active customers.
CREATE OR REPLACE TABLE profile_month AS
SELECT DATE_TRUNC('month', invoice_date) AS month,
       COUNT(DISTINCT customer_id) AS active_customers,
       COUNT(DISTINCT invoice)     AS orders,
       ROUND(SUM(revenue), 2)      AS revenue
FROM transactions GROUP BY 1 ORDER BY 1;

-- Order-size bands: small retail baskets vs wholesale-sized orders.
CREATE OR REPLACE TABLE profile_order_size AS
WITH orders AS (
    SELECT invoice, customer_id, SUM(revenue) AS order_value
    FROM transactions GROUP BY invoice, customer_id)
SELECT CASE WHEN order_value < 100  THEN '1: under 100'
            WHEN order_value < 500  THEN '2: 100-499'
            WHEN order_value < 2000 THEN '3: 500-1,999'
            ELSE '4: 2,000+' END AS order_band,
       COUNT(*) AS orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_orders,
       ROUND(100.0 * SUM(order_value) / SUM(SUM(order_value)) OVER (), 2) AS pct_revenue
FROM orders GROUP BY 1 ORDER BY 1;

-- Customer-level RFM table over the full period (input to segmentation).
CREATE OR REPLACE TABLE customer_rfm AS
SELECT customer_id,
       DATE_DIFF('day', MAX(invoice_date), (SELECT MAX(invoice_date) FROM transactions)) AS recency_days,
       COUNT(DISTINCT invoice)                         AS frequency,
       SUM(revenue)                                    AS monetary,
       SUM(revenue) / COUNT(DISTINCT invoice)          AS avg_order_value,
       DATE_DIFF('day', MIN(invoice_date), MAX(invoice_date)) AS tenure_days,
       ANY_VALUE(country)                              AS country
FROM transactions GROUP BY customer_id;
