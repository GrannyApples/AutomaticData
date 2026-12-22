-- En rad per orderrad. Saknade värden pekar på dimensionens 'Unknown'-rad (nyckel 0), raden behålls.
-- Antal är kvar med tecken: returer är negativa och flaggas i is_return.
SELECT l.source_key,
       COALESCE(CAST(strftime(l.order_timestamp, '%Y%m%d') AS INTEGER), 0) AS date_key,
       COALESCE(p.product_key, 0)  AS product_key,
       COALESCE(c.customer_key, 0) AS customer_key,
       COALESCE(k.country_key, 0)  AS country_key,
       l.invoice_id,
       l.order_timestamp,
       l.quantity,
       l.unit_price,
       l.quantity * l.unit_price   AS line_amount,
       COALESCE(l.quantity < 0, FALSE) AS is_return,
       l.source_row
FROM lines l
LEFT JOIN dim_product  p ON l.product_code = p.product_code
LEFT JOIN dim_customer c ON l.source_key = c.source_key AND l.customer_id = c.customer_id
LEFT JOIN dim_country  k ON l.country = k.country
ORDER BY l.source_key, l.source_row