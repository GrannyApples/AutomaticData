-- Produktkoden är en delad identifierare mellan källor. Namnet blir det vanligaste namnet för
-- koden (vid lika många förekomster det som kommer först i alfabetet). Nyckel 0 = 'Unknown'.
WITH name_counts AS (
    SELECT product_code, product_name, count(*) AS n
    FROM lines
    WHERE product_code IS NOT NULL AND product_name IS NOT NULL
    GROUP BY product_code, product_name
),
best_name AS (
    SELECT product_code, product_name
    FROM (
        SELECT *, row_number() OVER (PARTITION BY product_code ORDER BY n DESC, product_name) AS rk
        FROM name_counts
    )
    WHERE rk = 1
),
codes AS (
    SELECT DISTINCT product_code FROM lines WHERE product_code IS NOT NULL
)
SELECT row_number() OVER (ORDER BY c.product_code) AS product_key,
       c.product_code,
       b.product_name
FROM codes c
LEFT JOIN best_name b USING (product_code)
UNION ALL
SELECT 0, NULL, 'Unknown'