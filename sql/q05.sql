-- Q5. On-time % (delivered within promised minutes), night vs day, since launch.
-- Definitions: night = placed hour (IST) < 4; both segments since launch
-- (>= 2026-09-28 00:00 IST). Headline on-time is delivered_minutes <=
-- promised_minutes ("within"); the strict-< variant is carried alongside as
-- a labelled sensitivity because many orders land exactly on the promise.
-- Note the promise itself differs by segment in the data (night 15, day 10).
-- Answer shape: 2 rows (night, day).
SELECT
    CASE WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4 THEN 'night' ELSE 'day' END
        AS segment,
    COUNT(*) AS orders,
    CAST(SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS BIGINT)
        AS on_time_orders,
    100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END)
        / COUNT(*) AS on_time_pct,
    100.0 * SUM(CASE WHEN delivered_minutes < promised_minutes THEN 1 ELSE 0 END)
        / COUNT(*) AS on_time_pct_strict_lt_sensitivity
FROM cleaned_orders
WHERE ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY segment
ORDER BY CASE segment WHEN 'night' THEN 0 ELSE 1 END;
