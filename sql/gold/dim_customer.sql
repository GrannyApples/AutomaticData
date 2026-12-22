-- Kund-id är lokala för sin källa, så en kund identifieras av (källa, kund-id). Nyckel 0 = 'Unknown'.
SELECT row_number() OVER (ORDER BY source_key, customer_id) AS customer_key,
       source_key,
       customer_id
FROM (
    SELECT DISTINCT source_key, customer_id
    FROM lines
    WHERE customer_id IS NOT NULL
)
UNION ALL
SELECT 0, NULL, NULL