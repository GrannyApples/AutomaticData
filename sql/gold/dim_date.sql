WITH bounds AS (
    SELECT min(CAST(order_timestamp AS DATE)) AS lo,
           max(CAST(order_timestamp AS DATE)) AS hi
    FROM lines
),
days AS (
    SELECT CAST(unnest(generate_series(lo, hi, INTERVAL 1 DAY)) AS DATE) AS date
    FROM bounds
)
SELECT CAST(strftime(date, '%Y%m%d') AS INTEGER) AS date_key,
       date,
       year(date)      AS year,
       quarter(date)   AS quarter,
       month(date)     AS month,
       monthname(date) AS month_name,
       day(date)       AS day,
       dayname(date)   AS weekday_name,
       isodow(date) >= 6 AS is_weekend
FROM days
UNION ALL
SELECT 0, NULL, NULL, NULL, NULL, 'Unknown', NULL, 'Unknown', NULL