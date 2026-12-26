-- Q12. Experiment: night orders per ASSIGNED user, free-delivery vs control,
-- since launch, and % lift.
-- Denominator is every assigned user in experiment_assignment (including
-- users who never ordered) -- ITT. Numerator is cleaned night orders since
-- launch (>= 2026-09-28 00:00 IST, placed hour IST < 4) by that group's
-- users. Lift is computed from the unrounded per-user means.
-- Answer shape: 1 wide row.
WITH assigned AS (
    SELECT experiment_group, COUNT(DISTINCT customer_id) AS assigned_users
    FROM experiment_assignment
    GROUP BY experiment_group
),
night_orders AS (
    SELECT
        a.experiment_group,
        COUNT(*) AS night_orders
    FROM cleaned_orders o
    JOIN experiment_assignment a ON a.customer_id = o.customer_id
    WHERE o.ts_ist::TIMESTAMP >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM o.ts_ist::TIMESTAMP) < 4
    GROUP BY a.experiment_group
),
per_group AS (
    SELECT
        a.experiment_group,
        a.assigned_users,
        COALESCE(n.night_orders, 0) AS night_orders,
        COALESCE(n.night_orders, 0) * 1.0 / a.assigned_users
            AS night_orders_per_assigned_user
    FROM assigned a
    LEFT JOIN night_orders n ON n.experiment_group = a.experiment_group
)
SELECT
    MAX(CASE WHEN experiment_group = 'control' THEN assigned_users END)
        AS control_assigned_users,
    MAX(CASE WHEN experiment_group = 'control' THEN night_orders END)
        AS control_night_orders,
    MAX(CASE WHEN experiment_group = 'control'
             THEN night_orders_per_assigned_user END)
        AS control_night_orders_per_assigned_user,
    MAX(CASE WHEN experiment_group = 'free_delivery' THEN assigned_users END)
        AS free_delivery_assigned_users,
    MAX(CASE WHEN experiment_group = 'free_delivery' THEN night_orders END)
        AS free_delivery_night_orders,
    MAX(CASE WHEN experiment_group = 'free_delivery'
             THEN night_orders_per_assigned_user END)
        AS free_delivery_night_orders_per_assigned_user,
    100.0 * (
        MAX(CASE WHEN experiment_group = 'free_delivery'
                 THEN night_orders_per_assigned_user END)
        / MAX(CASE WHEN experiment_group = 'control'
                   THEN night_orders_per_assigned_user END)
        - 1
    ) AS lift_pct
FROM per_group;
