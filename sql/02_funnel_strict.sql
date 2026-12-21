-- Question: of the products people view, how many reach the cart, and how many carted products are bought?
-- Strict order: view, then cart, then purchase, for the SAME product in the SAME session.
-- Times have one-second resolution, so a tie counts as in order (cart before purchase).

-- name: pair_actions
-- Grain: session x product with at least one cart or purchase.
CREATE OR REPLACE TABLE pair_actions AS
WITH ordered AS (
    SELECT *,
           ROW_NUMBER()     OVER w AS action_number,
           LAG(event_type)  OVER w AS previous_type,
           LAG(event_time)  OVER w AS previous_time,
           MIN(event_time) FILTER (WHERE event_type = 'cart') OVER (PARTITION BY user_session, product_id) AS first_cart
    FROM actions
    WINDOW w AS (PARTITION BY user_session, product_id
                 ORDER BY event_time, CASE event_type WHEN 'cart' THEN 1 ELSE 2 END, price)
)
SELECT user_id, user_session, product_id,
       MIN(category_id)         AS category_id,
       MIN(category_code)       AS category_code,
       MIN(brand)               AS brand,
       MIN_BY(price, action_number)                                    AS price,
       ANY_VALUE(first_cart)                                           AS first_cart,
       MIN(event_time) FILTER (WHERE event_type = 'purchase')          AS first_purchase,
       -- the only purchase the strict funnel accepts: at or after the first cart
       MIN(event_time) FILTER (WHERE event_type = 'purchase' AND event_time >= first_cart) AS purchase_after_cart,
       -- time from the cart click directly before a purchase to that purchase
       MIN(date_diff('second', previous_time, event_time))
           FILTER (WHERE event_type = 'purchase' AND previous_type = 'cart') AS seconds_from_last_cart,
       BOOL_OR(action_number = 1 AND event_type = 'purchase')          AS purchase_came_first,
       COUNT(*) FILTER (WHERE event_type = 'purchase')                 AS units_bought
FROM ordered
GROUP BY user_id, user_session, product_id;

-- name: pair
-- Grain: session x product, viewed, carted or bought. One row carries every funnel step.
CREATE OR REPLACE TABLE pair AS
SELECT COALESCE(v.user_id, a.user_id)             AS user_id,
       COALESCE(v.user_session, a.user_session)   AS user_session,
       COALESCE(v.product_id, a.product_id)       AS product_id,
       COALESCE(v.category_id, a.category_id)     AS category_id,
       COALESCE(split_part(COALESCE(v.category_code, a.category_code), '.', 1), '(none)') AS main_category,
       COALESCE(v.category_code, a.category_code) AS category_code,
       COALESCE(v.brand, a.brand)                 AS brand,
       COALESCE(a.price, v.price)                 AS price,
       COALESCE(v.first_view, a.first_cart, a.first_purchase)::DATE AS day,
       v.first_view, a.first_cart, a.first_purchase, a.purchase_after_cart, a.seconds_from_last_cart, a.units_bought,
       v.first_view IS NOT NULL                                        AS viewed,
       COALESCE(a.first_cart >= v.first_view, FALSE)                   AS carted_strict,
       COALESCE(a.first_cart >= v.first_view AND a.purchase_after_cart IS NOT NULL, FALSE) AS bought_strict,
       a.first_purchase IS NOT NULL                                    AS bought_any
FROM pair_views v
FULL JOIN pair_actions a
  ON v.user_session = a.user_session AND v.product_id = a.product_id AND v.user_id = a.user_id;

-- name: strict_funnel
-- Grain: month x counting unit. The three units answer different questions and are never mixed.
SELECT strftime(day, '%Y-%m') AS month, 'product in a session' AS unit,
       COUNT(*) FILTER (WHERE viewed) AS viewed, COUNT(*) FILTER (WHERE carted_strict) AS carted,
       COUNT(*) FILTER (WHERE bought_strict) AS bought_after_cart, COUNT(*) FILTER (WHERE viewed AND bought_any) AS bought_any_path
FROM pair GROUP BY month
UNION ALL
SELECT strftime(day, '%Y-%m'), 'session',
       COUNT(DISTINCT user_session) FILTER (WHERE viewed), COUNT(DISTINCT user_session) FILTER (WHERE carted_strict),
       COUNT(DISTINCT user_session) FILTER (WHERE bought_strict), COUNT(DISTINCT user_session) FILTER (WHERE viewed AND bought_any)
FROM pair GROUP BY 1
UNION ALL
SELECT strftime(day, '%Y-%m'), 'user',
       COUNT(DISTINCT user_id) FILTER (WHERE viewed), COUNT(DISTINCT user_id) FILTER (WHERE carted_strict),
       COUNT(DISTINCT user_id) FILTER (WHERE bought_strict), COUNT(DISTINCT user_id) FILTER (WHERE viewed AND bought_any)
FROM pair GROUP BY 1
ORDER BY unit, month;
