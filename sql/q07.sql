-- Q7. Which city has the most negative contribution margin per night order?
-- Same margin formula as Q6, night orders since launch only, with the night
-- store cost allocated PER CITY: each city's own night-enabled stores x 56
-- nights (2026-09-28..2026-11-22) x 2300, from the store-night grid so
-- zero-order store-nights are included. (Pooled allocation across cities is
-- a sensitivity, not the headline: it can flip the worst city.)
-- Answer shape: 1 row per city, worst (most negative) first; rank 1 = answer.
WITH store_night_grid AS (
    SELECT s.store_id, s.city, d.night_date
    FROM stores s
    CROSS JOIN (
        SELECT UNNEST(generate_series(
            DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY)) AS night_date
    ) d
    WHERE s.night_enabled
),
store_cost_by_city AS (
    SELECT city, COUNT(*) AS store_nights, COUNT(*) * 2300.0 AS store_cost
    FROM store_night_grid
    GROUP BY city
),
night_orders AS (
    SELECT
        city,
        0.22 * (gmv - discount) + delivery_fee AS net_revenue,
        58.0 AS rider_cost,  -- night placed hours 0-3 all cost 58
        refund_amount
    FROM cleaned_orders
    WHERE ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM ts_ist::TIMESTAMP) < 4
),
city_totals AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        COUNT(*) * 7.0 AS packaging_cost,
        SUM(refund_amount) AS refunded_gmv
    FROM night_orders
    GROUP BY city
)
SELECT
    t.city,
    t.night_orders,
    s.store_nights,
    s.store_cost,
    t.net_revenue - t.rider_cost - t.packaging_cost AS contribution_before_store,
    t.net_revenue - t.rider_cost - t.packaging_cost - s.store_cost AS contribution,
    (t.net_revenue - t.rider_cost - t.packaging_cost - s.store_cost)
        / t.night_orders AS margin_per_night_order,
    (t.net_revenue - t.rider_cost - t.packaging_cost - s.store_cost
        - 0.22 * t.refunded_gmv) / t.night_orders
        AS margin_per_night_order_refund_adjusted,
    RANK() OVER (
        ORDER BY (t.net_revenue - t.rider_cost - t.packaging_cost - s.store_cost)
                 / t.night_orders ASC
    ) AS rank
FROM city_totals t
JOIN store_cost_by_city s ON s.city = t.city
ORDER BY margin_per_night_order ASC;
