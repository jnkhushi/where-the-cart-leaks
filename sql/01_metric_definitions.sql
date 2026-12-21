-- Question: what share of users, and what share of sessions, buy? The two answers differ and must not be mixed.
-- Clean window: 8-13 and 18-30 November 2019, when at least 96% of purchases have a logged cart before them.
-- Before 8 November fewer than 6 in 10 purchases on any day have a logged cart. 14-17 November is a purchase-logging
-- outage and the sale around it. See docs/methodology.md.

-- name: window_days
-- Every later file reads this table, so the window is defined once.
CREATE OR REPLACE TABLE window_days AS
SELECT day::DATE AS day,
       CASE WHEN day < DATE '2019-11-01' THEN 'october'
            WHEN day BETWEEN DATE '2019-11-14' AND DATE '2019-11-17' THEN 'outage_and_sale'
            WHEN day < DATE '2019-11-08' THEN 'november_before_cart_logging'
            ELSE 'clean' END AS period
FROM generate_series(DATE '2019-10-01', DATE '2019-11-30', INTERVAL 1 DAY) t(day);

-- name: user_and_session_conversion
-- Grain: one row per period and unit. Denominator: users (or sessions) with at least one product view in the period.
-- Numerators: cart = at least one cart after a view of the same product; purchase = any purchase in the period.
WITH base AS (
    SELECT p.user_id, p.user_session, w.period, p.viewed, p.carted_strict, p.bought_strict, p.bought_any
    FROM pair p JOIN window_days w USING (day)
),
per_session AS (
    SELECT period, user_id, user_session, BOOL_OR(viewed) AS viewed, BOOL_OR(carted_strict) AS carted,
           BOOL_OR(bought_strict) AS bought_after_cart, BOOL_OR(bought_any) AS bought
    FROM base GROUP BY ALL
),
per_user AS (
    SELECT period, user_id, BOOL_OR(viewed) AS viewed, BOOL_OR(carted) AS carted,
           BOOL_OR(bought_after_cart) AS bought_after_cart, BOOL_OR(bought) AS bought
    FROM per_session GROUP BY ALL
)
SELECT period, 'session' AS unit, COUNT(*) AS viewers, SUM(carted::INT) AS carters, SUM(bought_after_cart::INT) AS bought_after_cart,
       SUM(bought::INT) AS buyers, buyers / viewers AS conversion, carters / viewers AS view_to_cart, SUM(bought_after_cart::INT) / carters AS cart_to_purchase
FROM per_session WHERE viewed GROUP BY period
UNION ALL
SELECT period, 'user', COUNT(*), SUM(carted::INT), SUM(bought_after_cart::INT), SUM(bought::INT),
       SUM(bought::INT) / COUNT(*), SUM(carted::INT) / COUNT(*), SUM(bought_after_cart::INT) / SUM(carted::INT)
FROM per_user WHERE viewed GROUP BY period
ORDER BY unit, period;
