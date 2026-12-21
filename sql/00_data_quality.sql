-- Question: which records can the analysis rely on, and how many does each rule affect?
-- Reads `events` (all raw rows) plus the tables from 00_build_base.sql. Nothing is changed here.

-- name: totals_by_type
-- Grain: month x event type.
SELECT strftime(event_date, '%Y-%m') AS month, event_type,
       COUNT(*)                                   AS event_rows,
       COUNT(*) FILTER (WHERE price <= 0)         AS zero_price,
       COUNT(*) FILTER (WHERE price >= 2500)      AS price_2500_plus,
       COUNT(*) FILTER (WHERE category_code IS NULL) AS no_category_code,
       COUNT(*) FILTER (WHERE brand IS NULL)      AS no_brand,
       COUNT(*) FILTER (WHERE user_session IS NULL) AS no_session,
       MIN(price) AS min_price, MEDIAN(price) AS median_price, MAX(price) AS max_price
FROM events
GROUP BY ALL
ORDER BY ALL;

-- name: dq_schema
CREATE OR REPLACE TABLE dq_bucket (bucket INTEGER, users BIGINT, sessions BIGINT, sessions_over_24h BIGINT,
                                   events_in_long_sessions BIGINT, event_rows BIGINT, distinct_rows BIGINT, bot_events BIGINT);

-- name: dq_insert (per bucket)
-- A repeated row has the same value in every column. A 64-bit hash of the row stands in for the full comparison.
INSERT INTO dq_bucket
WITH per_session AS (
    SELECT user_id, user_session, COUNT(*) AS n,
           COUNT(DISTINCT hash(event_time, event_type, product_id, price)) AS n_distinct,
           MAX(event_time) - MIN(event_time) > INTERVAL 24 HOUR AS is_long
    FROM events
    WHERE user_id % 8 = $b
    GROUP BY user_id, user_session
)
SELECT $b, COUNT(DISTINCT user_id), COUNT(*), COUNT(*) FILTER (WHERE is_long),
       COALESCE(SUM(n) FILTER (WHERE is_long), 0), SUM(n), SUM(n_distinct),
       COALESCE(SUM(n) FILTER (WHERE user_id IN (SELECT user_id FROM bot_users)), 0)
FROM per_session;

-- name: volume_checks
SELECT SUM(users) AS users, SUM(sessions) AS sessions, SUM(sessions_over_24h) AS sessions_over_24h,
       SUM(events_in_long_sessions) AS events_in_long_sessions, SUM(event_rows) AS event_rows,
       SUM(event_rows) - SUM(distinct_rows) AS repeated_rows, SUM(bot_events) AS bot_events,
       (SELECT COUNT(*) FROM bot_users) AS bot_users
FROM dq_bucket;

-- name: purchase_history_checks
-- Grain: month. Unit: session x product with at least one purchase.
WITH bought AS (
    SELECT user_session, product_id, MIN(event_time) AS first_purchase, MAX(event_time) AS last_purchase
    FROM actions WHERE event_type = 'purchase' GROUP BY ALL
),
carted AS (
    SELECT user_session, product_id, MIN(event_time) AS first_cart
    FROM actions WHERE event_type = 'cart' GROUP BY ALL
)
SELECT strftime(b.first_purchase, '%Y-%m') AS month,
       COUNT(*) AS purchased_pairs,
       COUNT(*) FILTER (WHERE v.first_view IS NULL OR v.first_view > b.last_purchase) AS without_prior_view,
       COUNT(*) FILTER (WHERE k.first_cart IS NULL OR k.first_cart > b.last_purchase) AS without_prior_cart
FROM bought b
LEFT JOIN pair_views v USING (user_session, product_id)
LEFT JOIN carted k USING (user_session, product_id)
GROUP BY month ORDER BY month;

-- name: cart_coverage_by_day
-- The check that shapes the whole analysis: what share of purchases have a logged cart before them?
-- If the store logged every cart, this would be close to 1 and stable. Jumps while purchases stay flat mean
-- the logging or the checkout flow changed, not the customers.
WITH pair AS (
    SELECT user_session, product_id, ANY_VALUE(split_part(category_code, '.', 1)) AS main_category,
           MIN(event_time) FILTER (WHERE event_type = 'cart')     AS first_cart,
           MAX(event_time) FILTER (WHERE event_type = 'purchase') AS last_purchase,
           MIN(event_time)::DATE AS day
    FROM actions GROUP BY user_session, product_id
)
SELECT day, COALESCE(main_category, '(none)') AS main_category,
       COUNT(first_cart)    AS carted_pairs,
       COUNT(last_purchase) AS purchased_pairs,
       COUNT(*) FILTER (WHERE first_cart <= last_purchase) AS purchased_with_cart
FROM pair
GROUP BY ALL
ORDER BY ALL;
