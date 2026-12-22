-- Ett land per rad. Nyckel 0 = 'Unknown'.
SELECT row_number() OVER (ORDER BY country) AS country_key,
       country
FROM (
    SELECT DISTINCT country FROM lines WHERE country IS NOT NULL
)
UNION ALL
SELECT 0, 'Unknown'