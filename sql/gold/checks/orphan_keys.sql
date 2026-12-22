-- Varje rad ska ha 0 föräldralösa nycklar: alla nycklar i faktatabellen måste finnas i sin dimension.
SELECT 'dim_date' AS dimension, count(*) AS orphans
FROM fact_order_line f LEFT JOIN dim_date d USING (date_key) WHERE d.date_key IS NULL
UNION ALL
SELECT 'dim_product', count(*)
FROM fact_order_line f LEFT JOIN dim_product d USING (product_key) WHERE d.product_key IS NULL
UNION ALL
SELECT 'dim_customer', count(*)
FROM fact_order_line f LEFT JOIN dim_customer d USING (customer_key) WHERE d.customer_key IS NULL
UNION ALL
SELECT 'dim_country', count(*)
FROM fact_order_line f LEFT JOIN dim_country d USING (country_key) WHERE d.country_key IS NULL
UNION ALL
SELECT 'dim_source', count(*)
FROM fact_order_line f LEFT JOIN dim_source d USING (source_key) WHERE d.source_key IS NULL