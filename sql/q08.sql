-- Q8. Night repeat rate: of customers with at least one night order since
-- launch, what % placed 2 or more NIGHT orders since launch?
-- (Repeat counts night orders only -- not any orders. Night = placed hour
-- IST < 4; since launch >= 2026-09-28 00:00 IST. Late-joining customers
-- have less time to repeat: censoring caveat belongs with this number.)
-- Answer shape: 1 row.
WITH night_orders_per_customer AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM cleaned_orders
    WHERE ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    CAST(SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS BIGINT) AS repeat_customers,
    100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*)
        AS night_repeat_rate_pct
FROM night_orders_per_customer;
