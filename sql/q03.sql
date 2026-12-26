-- Q3. What share of orders since launch are night orders (%)?
-- Definitions: night = placed hour (IST) < 4, i.e. [00:00, 04:00) IST;
-- since launch = placed on/after 2026-09-28 00:00 IST. Night is derived
-- from ts_ist here, not from the precomputed is_night flag, so this query
-- independently checks that flag.
-- Answer shape: 1 row.
SELECT
    COUNT(*) AS orders_since_launch,
    CAST(SUM(CASE WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4 THEN 1 ELSE 0 END) AS BIGINT)
        AS night_orders,
    100.0 * SUM(CASE WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4 THEN 1 ELSE 0 END)
        / COUNT(*) AS night_share_pct
FROM cleaned_orders
WHERE ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00';
