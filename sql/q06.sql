-- Q6. Contribution margin per order, night vs day, since launch.
-- Formula (cost sheet): net revenue = 0.22 * (GMV - discount) + delivery_fee;
-- minus rider cost by PLACED hour IST (0-3: 58, 4-5: 42, 6-21: 34, 22-23: 42);
-- minus packaging 7/order; minus night store cost 2300 per night-enabled
-- store per night since launch. Day store cost = 0 as specified.
-- Store cost comes from the store-night GRID (16 night-enabled stores x 56
-- nights, 2026-09-28..2026-11-22 = 896 store-nights x 2300), built by
-- LEFT JOIN so store-nights with zero orders still carry their 2300.
-- Headline is cost-sheet-literal (refunds not in margin); the refund-adjusted
-- decision variant (gross margin 0.22 reversed on refunded GMV) is alongside.
-- Answer shape: 2 rows (night, day).
WITH store_night_grid AS (
    SELECT s.store_id, s.city, d.night_date
    FROM stores s
    CROSS JOIN (
        SELECT UNNEST(generate_series(
            DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY)) AS night_date
    ) d
    WHERE s.night_enabled
),
store_cost AS (
    SELECT COUNT(*) AS store_nights, COUNT(*) * 2300.0 AS store_cost
    FROM store_night_grid
),
orders_since_launch AS (
    SELECT
        CASE WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4 THEN 'night' ELSE 'day' END
            AS segment,
        0.22 * (gmv - discount) + delivery_fee AS net_revenue,
        CASE
            WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4 THEN 58.0
            WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 6 THEN 42.0
            WHEN EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 22 THEN 34.0
            ELSE 42.0
        END AS rider_cost,
        refund_amount
    FROM cleaned_orders
    WHERE ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
),
segment_totals AS (
    SELECT
        segment,
        COUNT(*) AS orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        COUNT(*) * 7.0 AS packaging_cost,
        SUM(refund_amount) AS refunded_gmv
    FROM orders_since_launch
    GROUP BY segment
)
SELECT
    t.segment,
    t.orders,
    t.net_revenue,
    t.rider_cost,
    t.packaging_cost,
    CASE WHEN t.segment = 'night' THEN (SELECT store_cost FROM store_cost)
         ELSE 0.0 END AS store_cost,
    CASE WHEN t.segment = 'night' THEN (SELECT store_nights FROM store_cost)
         ELSE 0 END AS store_nights,
    t.net_revenue - t.rider_cost - t.packaging_cost
        - CASE WHEN t.segment = 'night' THEN (SELECT store_cost FROM store_cost)
               ELSE 0.0 END AS contribution,
    (t.net_revenue - t.rider_cost - t.packaging_cost
        - CASE WHEN t.segment = 'night' THEN (SELECT store_cost FROM store_cost)
               ELSE 0.0 END) / t.orders AS margin_per_order,
    (t.net_revenue - t.rider_cost - t.packaging_cost
        - CASE WHEN t.segment = 'night' THEN (SELECT store_cost FROM store_cost)
               ELSE 0.0 END
        - 0.22 * t.refunded_gmv) / t.orders
        AS margin_per_order_refund_adjusted
FROM segment_totals t
ORDER BY CASE t.segment WHEN 'night' THEN 0 ELSE 1 END;
