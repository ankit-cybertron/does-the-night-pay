-- Q9. Refund rate (refunded GMV as % of GMV), night vs day, since launch.
-- Refunds are attributed to the ORIGINAL order's segment and launch window
-- (orig_is_night / orig_ts_ist on the refunds table), not to the refund
-- timestamp -- a refund lands ~6h after its order, so timestamp attribution
-- would move night refunds into the day segment. Both segments since launch.
-- Answer shape: 2 rows (night, day).
WITH orders_since_launch AS (
    SELECT
        CASE WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4 THEN 'night' ELSE 'day' END
            AS segment,
        gmv
    FROM cleaned_orders
    WHERE ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
),
gmv_by_segment AS (
    SELECT segment, COUNT(*) AS orders, SUM(gmv) AS gmv
    FROM orders_since_launch
    GROUP BY segment
),
refunds_by_segment AS (
    SELECT
        CASE WHEN orig_is_night THEN 'night' ELSE 'day' END AS segment,
        SUM(refund_amount) AS refunded_gmv
    FROM refunds
    WHERE orig_ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
    GROUP BY segment
)
SELECT
    g.segment,
    g.orders,
    g.gmv,
    COALESCE(r.refunded_gmv, 0) AS refunded_gmv,
    100.0 * COALESCE(r.refunded_gmv, 0) / g.gmv AS refund_rate_pct
FROM gmv_by_segment g
LEFT JOIN refunds_by_segment r ON r.segment = g.segment
ORDER BY CASE g.segment WHEN 'night' THEN 0 ELSE 1 END;
