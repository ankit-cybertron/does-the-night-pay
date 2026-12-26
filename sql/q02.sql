-- Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
-- Definitions: since launch = placed on/after 2026-09-28 00:00 IST.
-- Net GMV = GMV - refunds ONLY (discounts are not subtracted here; they
-- enter Q6 margin, not Q2). Refunds are attributed to the ORIGINAL order's
-- city and launch window (orig_ts_ist), not the refund timestamp.
-- Answer shape: 1 row per city, ranked by net_gmv descending.
WITH orders_since_launch AS (
    SELECT city, gmv
    FROM cleaned_orders
    WHERE ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
),
refunds_since_launch AS (
    SELECT city, refund_amount
    FROM refunds
    WHERE orig_ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
),
gmv_by_city AS (
    SELECT city, COUNT(*) AS orders, SUM(gmv) AS gmv
    FROM orders_since_launch
    GROUP BY city
),
refunds_by_city AS (
    SELECT city, SUM(refund_amount) AS refunds
    FROM refunds_since_launch
    GROUP BY city
)
SELECT
    g.city,
    g.orders,
    g.gmv,
    COALESCE(r.refunds, 0) AS refunds,
    g.gmv - COALESCE(r.refunds, 0) AS net_gmv,
    RANK() OVER (ORDER BY g.gmv - COALESCE(r.refunds, 0) DESC) AS rank
FROM gmv_by_city g
LEFT JOIN refunds_by_city r ON r.city = g.city
ORDER BY net_gmv DESC;
