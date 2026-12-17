-- 01_clean.sql: load the raw transactions and build a clean line-item table.
-- Every exclusion is counted in clean_audit so the cleaning is reproducible and reportable.

CREATE OR REPLACE TABLE raw AS
SELECT * FROM read_csv('data/raw/online_retail_ii.csv', header = true,
    types = {'Invoice': 'VARCHAR', 'StockCode': 'VARCHAR', 'Customer ID': 'DOUBLE'});

-- Non-product stock codes: postage, manual adjustments, fees, discounts, samples.
CREATE OR REPLACE TABLE non_product_codes AS
SELECT UNNEST(['POST','DOT','M','m','D','C2','CRUK','BANK CHARGES','AMAZONFEE',
               'S','B','PADS','ADJUST','ADJUST2','TEST001','TEST002','gift_0001_10',
               'gift_0001_20','gift_0001_30','gift_0001_40','gift_0001_50','SP1002']) AS code;

CREATE OR REPLACE TABLE flagged AS
SELECT *,
       ROW_NUMBER() OVER (PARTITION BY Invoice, StockCode, Description, Quantity,
                          InvoiceDate, Price, "Customer ID", Country) > 1 AS is_duplicate,
       "Customer ID" IS NULL                    AS missing_customer,
       Invoice LIKE 'C%'                        AS is_cancellation,
       Price <= 0 OR Quantity <= 0              AS non_positive,
       StockCode IN (SELECT code FROM non_product_codes) AS non_product
FROM raw;

CREATE OR REPLACE TABLE clean_audit AS
SELECT 'raw rows'                                  AS step, COUNT(*) AS n_rows FROM flagged
UNION ALL SELECT 'exact duplicate rows',           COUNT(*) FILTER (WHERE is_duplicate) FROM flagged
UNION ALL SELECT 'missing customer id',            COUNT(*) FILTER (WHERE missing_customer) FROM flagged
UNION ALL SELECT 'cancellation lines',             COUNT(*) FILTER (WHERE is_cancellation) FROM flagged
UNION ALL SELECT 'zero/negative price or quantity',COUNT(*) FILTER (WHERE non_positive) FROM flagged
UNION ALL SELECT 'non-product codes (postage, fees)', COUNT(*) FILTER (WHERE non_product) FROM flagged
UNION ALL SELECT 'missing OR duplicate',           COUNT(*) FILTER (WHERE is_duplicate OR missing_customer) FROM flagged
UNION ALL SELECT 'clean rows kept', COUNT(*) FILTER (WHERE NOT (is_duplicate OR missing_customer
                     OR is_cancellation OR non_positive OR non_product)) FROM flagged;

-- Cancellations are kept separately: they feed the per-customer return rate.
CREATE OR REPLACE TABLE cancellations AS
SELECT CAST("Customer ID" AS INTEGER) AS customer_id, InvoiceDate AS invoice_date,
       -Quantity * Price AS cancelled_value
FROM flagged
WHERE is_cancellation AND NOT is_duplicate AND NOT missing_customer AND NOT non_product;

CREATE OR REPLACE TABLE transactions AS
SELECT Invoice AS invoice, StockCode AS stock_code, Description AS description,
       Quantity AS quantity, InvoiceDate AS invoice_date, Price AS price,
       Quantity * Price AS revenue, CAST("Customer ID" AS INTEGER) AS customer_id,
       Country AS country
FROM flagged
WHERE NOT (is_duplicate OR missing_customer OR is_cancellation OR non_positive OR non_product);
