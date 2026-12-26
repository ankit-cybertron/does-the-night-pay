-- Q4. Average order value (GMV) of night and of day orders since launch.
-- Definitions: night = placed hour (IST) < 4 ([00:00, 04:00)); day is
-- everything else; BOTH segments are since launch (>= 2026-09-28 00:00 IST).
-- AOV is gross GMV per order (refunds/discounts not subtracted).
-- Answer shape: 2 rows (night, day).
SELECT
    CASE WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4 THEN 'night' ELSE 'day' END
        AS segment,
    COUNT(*) AS orders,
    SUM(gmv) AS gmv,
    AVG(gmv) AS aov
FROM cleaned_orders
WHERE ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY segment
ORDER BY CASE segment WHEN 'night' THEN 0 ELSE 1 END;
