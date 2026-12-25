-- Question: which categories, price bands, brands and users lose the most between view, cart and purchase?
-- Clean window only. Unit: product in a session. "Cart" and "bought" follow the strict order in 02_funnel_strict.sql.

-- name: brand_tier
-- Top 5 brands by purchase value in the clean window; every other named brand; and products with no brand recorded.
CREATE OR REPLACE TABLE top_brands AS
SELECT brand
FROM actions JOIN window_days w ON w.day = event_time::DATE
WHERE event_type = 'purchase' AND w.period = 'clean' AND brand IS NOT NULL
GROUP BY brand ORDER BY SUM(price) DESC LIMIT 5;

-- name: first_seen
-- A user's first day in the data. On a given day the user is "returning" if first seen on an earlier day.
-- The clean window opens 38 days into the data, so a "new" user has been absent for at least 38 days.
CREATE OR REPLACE TABLE first_seen AS
SELECT user_id, MIN(day) AS first_day FROM pair GROUP BY user_id;

-- name: prior_buyers
CREATE OR REPLACE TABLE prior_buyers AS
SELECT user_id, MIN(event_time)::DATE AS first_buy_day FROM actions WHERE event_type = 'purchase' GROUP BY user_id;

-- name: segmented
-- Grain: session x product in the clean window, with one label per segment dimension.
CREATE OR REPLACE TABLE segmented AS
SELECT p.user_id, p.user_session, p.product_id, p.category_id, p.main_category, p.category_code, p.brand, p.price, p.day,
       p.first_cart, p.purchase_after_cart, p.viewed, p.carted_strict, p.bought_strict, p.bought_any,
       CASE WHEN p.price < 50 THEN '1. Under 50' WHEN p.price < 100 THEN '2. 50-100' WHEN p.price < 200 THEN '3. 100-200'
            WHEN p.price < 500 THEN '4. 200-500' ELSE '5. 500 and over' END AS price_band,
       CASE WHEN p.brand IS NULL THEN 'No brand recorded'
            WHEN p.brand IN (SELECT brand FROM top_brands) THEN 'Top 5 brands' ELSE 'Other brands' END AS brand_tier,
       CASE WHEN b.first_buy_day < p.day THEN 'Bought before' WHEN f.first_day < p.day THEN 'Visited before'
            ELSE 'New' END AS user_type
FROM pair p
JOIN window_days w ON w.day = p.day AND w.period = 'clean'
JOIN first_seen f ON f.user_id = p.user_id
LEFT JOIN prior_buyers b ON b.user_id = p.user_id;

-- name: segment_funnel
-- Grain: one row per segment value. `lost_after_cart` counts carted products not bought in the same session.
WITH long AS (
    UNPIVOT (SELECT main_category, price_band, brand_tier, user_type, price, viewed, carted_strict, bought_strict, bought_any FROM segmented)
    ON main_category, price_band, brand_tier, user_type INTO NAME dimension VALUE segment
)
SELECT dimension, segment,
       COUNT(*) FILTER (WHERE viewed) AS n_viewed, COUNT(*) FILTER (WHERE carted_strict) AS n_carted,
       COUNT(*) FILTER (WHERE bought_strict) AS n_bought,
       n_carted / n_viewed AS view_to_cart, n_bought / n_carted AS cart_to_purchase, n_bought / n_viewed AS view_to_purchase,
       n_carted - n_bought AS lost_after_cart,
       SUM(price) FILTER (WHERE carted_strict AND NOT bought_strict) AS value_lost_after_cart
FROM long
GROUP BY dimension, segment
HAVING n_carted >= 1000
ORDER BY dimension, segment;

-- name: price_within_category
-- Is it price, or is it what expensive products happen to be? Each product is ranked against others of the
-- same product type (`category_id`, finer than main category; quartiles of the prices people carted). Rows are then totalled by main category.
-- PERCENT_RANK keeps equal prices in the same quartile, so the result does not depend on row order.
WITH ranked AS (
    SELECT main_category, bought_strict, 1 + LEAST(3, FLOOR(4 * PERCENT_RANK() OVER (PARTITION BY category_id ORDER BY price)))::INTEGER AS price_quartile
    FROM segmented WHERE carted_strict
)
SELECT price_quartile, main_category, COUNT(*) AS carted, AVG(bought_strict::INT) AS cart_to_purchase
FROM ranked GROUP BY ALL HAVING COUNT(*) >= 500 ORDER BY main_category, price_quartile;

-- name: price_and_type
-- How much of the price pattern would product type alone predict? `expected` gives every cart the average completion of its own type.
-- `share_in_shared_types` is the share of the band's carts in types where both the cheapest and the dearest band have at least 100 carts.
WITH carted AS (
    SELECT category_id, price_band, bought_strict::INT AS bought FROM segmented WHERE carted_strict
),
type AS (
    SELECT category_id, AVG(bought) AS type_rate,
           COUNT(*) FILTER (WHERE price_band = '1. Under 50') >= 100 AND COUNT(*) FILTER (WHERE price_band = '5. 500 and over') >= 100 AS is_shared
    FROM carted GROUP BY category_id
)
SELECT price_band, COUNT(*) AS carted, AVG(bought) AS cart_to_purchase, AVG(type_rate) AS expected, AVG(is_shared::INT) AS share_in_shared_types,
       COUNT(DISTINCT category_id) AS product_types
FROM carted JOIN type USING (category_id) GROUP BY price_band ORDER BY price_band;

-- name: user_type_within_category
-- Does the gap between user types hold inside each category, and for products with and without a recorded brand?
SELECT main_category, user_type, brand_tier = 'No brand recorded' AS no_brand, COUNT(*) AS carted, SUM(bought_strict::INT) AS bought
FROM segmented WHERE carted_strict
GROUP BY ALL ORDER BY ALL;

-- name: user_cells
-- Grain: segment value x identical users. Feeds the user-level bootstrap in Python.
-- views/carts/buys are per user within the segment; `users` is how many users share those numbers.
WITH long AS (
    UNPIVOT (SELECT user_id, main_category, price_band, brand_tier, user_type, viewed, carted_strict, bought_strict FROM segmented)
    ON main_category, price_band, brand_tier, user_type INTO NAME dimension VALUE segment
),
per_user AS (
    SELECT dimension, segment, user_id, COUNT(*) FILTER (WHERE viewed) AS views,
           COUNT(*) FILTER (WHERE carted_strict) AS carts, COUNT(*) FILTER (WHERE bought_strict) AS buys
    FROM long GROUP BY ALL
)
SELECT dimension, segment, views, carts, buys, COUNT(*) AS users
FROM per_user GROUP BY ALL;
