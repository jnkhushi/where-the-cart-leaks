-- Builds the small tables every later question reads, so 110 million events are scanned only once.
-- `events` is a view over the Parquet files. Statements between the markers run once per user bucket ($b)
-- to keep memory low; a user never spans two buckets.

-- name: bot_users
-- Exclusion rule: a user with more than 500 product views in one day is treated as automated.
CREATE OR REPLACE TABLE bot_users AS
SELECT DISTINCT user_id
FROM (
    SELECT user_id, event_date
    FROM events
    WHERE event_type = 'view'
    GROUP BY user_id, event_date
    HAVING COUNT(*) > 500
);

-- name: actions
-- Grain: one row per distinct cart or purchase event. Exact repeats are removed here
-- (same user, session, product, type, price and second).
CREATE OR REPLACE TABLE actions AS
SELECT DISTINCT event_time, event_type, product_id, category_id, category_code, brand, price, user_id, user_session
FROM events
WHERE event_type IN ('cart', 'purchase')
  AND price > 0
  AND user_session IS NOT NULL
  AND user_id NOT IN (SELECT user_id FROM bot_users);

-- name: pair_views_schema
-- Grain: one row per session x product that was viewed at least once.
CREATE OR REPLACE TABLE pair_views (
    user_id INTEGER, user_session UUID, product_id INTEGER, category_id BIGINT, category_code VARCHAR,
    brand VARCHAR, price DECIMAL(10,2), first_view TIMESTAMP, views INTEGER
);

-- name: pair_views_insert (per bucket)
INSERT INTO pair_views
SELECT user_id, user_session, product_id,
       ANY_VALUE(category_id), ANY_VALUE(category_code), ANY_VALUE(brand),
       MIN_BY(price, event_time), MIN(event_time), COUNT(*)
FROM events
WHERE event_type = 'view'
  AND price > 0
  AND user_session IS NOT NULL
  AND user_id % 8 = $b
  AND user_id NOT IN (SELECT user_id FROM bot_users)
GROUP BY user_id, user_session, product_id;
