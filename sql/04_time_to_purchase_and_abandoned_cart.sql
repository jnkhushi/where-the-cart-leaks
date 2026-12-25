-- Question: how fast do carts turn into purchases, and what are the ones that never do worth?
-- Abandoned (working definition): a product added to the cart and not bought by the same user, in any session, within 7 days.
-- The data has no cart-removal event, so this cannot say whether the item was taken out of the cart.

-- name: carts_7d
-- Grain: user x product first carted between 18 and 23 November. These are the only clean days with a full 7 days of
-- follow-up before the data ends, and with no overlap with the 14-17 November outage.
CREATE OR REPLACE TABLE carts_7d AS
WITH carted AS (
    SELECT user_id, product_id, MIN(category_id) AS category_id, MIN(category_code) AS category_code,
           MIN(brand) AS brand, MIN(event_time) AS carted_at, MIN_BY(price, (event_time, price)) AS price
    FROM actions
    WHERE event_type = 'cart' AND event_time >= TIMESTAMP '2019-11-18' AND event_time < TIMESTAMP '2019-11-24'
    GROUP BY user_id, product_id
),
bought AS (
    SELECT user_id, product_id, category_id, event_time FROM actions
    WHERE event_type = 'purchase' AND event_time >= TIMESTAMP '2019-11-18'
),
same_product AS (
    SELECT k.user_id, k.product_id, MIN(b.event_time) AS bought_at
    FROM carted k JOIN bought b ON b.user_id = k.user_id AND b.product_id = k.product_id
     AND b.event_time >= k.carted_at AND b.event_time < k.carted_at + INTERVAL 7 DAY
    GROUP BY ALL
),
same_category AS (                       -- bought something else of the same kind instead
    SELECT DISTINCT k.user_id, k.product_id
    FROM carted k JOIN bought b ON b.user_id = k.user_id AND b.category_id = k.category_id AND b.product_id <> k.product_id
     AND b.event_time >= k.carted_at - INTERVAL 1 DAY AND b.event_time < k.carted_at + INTERVAL 7 DAY
)
SELECT k.*, p.bought_at,
       CASE WHEN p.bought_at IS NOT NULL THEN 'bought'
            WHEN c.user_id IS NOT NULL THEN 'bought a substitute'
            ELSE 'abandoned' END AS outcome
FROM carted k
LEFT JOIN same_product p USING (user_id, product_id)
LEFT JOIN same_category c USING (user_id, product_id);

-- name: time_to_purchase
-- Grain: elapsed-time band. Share of all carts that were bought by the end of each band.
WITH t AS (SELECT date_diff('second', carted_at, bought_at) AS s FROM carts_7d)
SELECT * FROM (
    SELECT u.band, u.max_seconds, COUNT(*) FILTER (WHERE s < u.max_seconds) AS bought_by_then,
           COUNT(*) FILTER (WHERE s < u.max_seconds) / COUNT(*) AS share_of_carts,
           COUNT(*) FILTER (WHERE s < u.max_seconds) / COUNT(s) AS share_of_purchases
    FROM t CROSS JOIN (VALUES ('5 minutes', 300), ('30 minutes', 1800), ('1 hour', 3600), ('24 hours', 86400),
                              ('3 days', 259200), ('7 days', 604800)) u(band, max_seconds)
    GROUP BY u.band, u.max_seconds)
ORDER BY max_seconds;

-- name: median_time
SELECT MEDIAN(date_diff('second', carted_at, bought_at)) / 60.0 AS median_minutes,
       QUANTILE_CONT(date_diff('second', carted_at, bought_at), 0.9) / 60.0 AS p90_minutes
FROM carts_7d WHERE bought_at IS NOT NULL;

-- name: abandoned_value
-- Grain: outcome. Value is the price when first carted, one unit per user and product.
SELECT outcome, COUNT(*) AS carts, COUNT(DISTINCT user_id) AS users, SUM(price) AS value, AVG(price) AS average_price,
       COUNT(*) / SUM(COUNT(*)) OVER () AS share_of_carts, SUM(price) / SUM(SUM(price)) OVER () AS share_of_value
FROM carts_7d GROUP BY outcome ORDER BY carts DESC;

-- name: abandoned_by_price
WITH b AS (
    SELECT *, CASE WHEN price < 50 THEN '1. Under 50' WHEN price < 100 THEN '2. 50-100' WHEN price < 200 THEN '3. 100-200'
                   WHEN price < 500 THEN '4. 200-500' ELSE '5. 500 and over' END AS price_band
    FROM carts_7d)
SELECT price_band, COUNT(*) AS carts, AVG((outcome = 'bought')::INT) AS bought_rate, AVG((outcome = 'bought a substitute')::INT) AS substitute_rate,
       AVG((outcome = 'abandoned')::INT) AS abandoned_rate, SUM(price) FILTER (WHERE outcome = 'abandoned') AS abandoned_value
FROM b GROUP BY price_band ORDER BY price_band;

-- name: cart_buys
-- Grain: cart x purchase by the same user in the same category. Early: from 1 day before to 1 hour after the cart. Late: 1 hour to 7 days after.
CREATE OR REPLACE TEMP TABLE cart_buys AS
SELECT k.user_id, k.product_id, k.carted_at, b.product_id AS bought_product, b.event_time AS bought_time, b.price AS bought_price,
       b.event_time >= k.carted_at - INTERVAL 1 DAY  AND b.event_time < k.carted_at + INTERVAL 1 HOUR AS is_early,
       b.event_time >= k.carted_at + INTERVAL 1 HOUR AND b.event_time < k.carted_at + INTERVAL 7 DAY  AS is_late
FROM carts_7d k
JOIN actions b ON b.user_id = k.user_id AND b.category_id = k.category_id AND b.event_type = 'purchase' AND b.event_time >= TIMESTAMP '2019-11-17';

-- name: stalled_carts
-- Grain: user x product. Carts still unbought, with no substitute bought, one hour later.
CREATE OR REPLACE TABLE stalled_carts AS
SELECT k.user_id, k.product_id, k.category_id, k.price, k.carted_at
FROM carts_7d k ANTI JOIN (SELECT * FROM cart_buys WHERE is_early) e USING (user_id, product_id);

-- name: stalled_users
-- Grain: user. Users with at least one stalled cart from 18-23 November.
-- Do they come back? `returned_at` is their first product view, of ANY product, more than one hour after the first stalled cart, within 7 days.
CREATE OR REPLACE TABLE stalled_users AS
WITH per_user AS (
    SELECT user_id, MIN(carted_at) AS stalled_at, COUNT(*) AS stalled_products, MAX(price) AS top_price, SUM(price) AS stalled_value
    FROM stalled_carts GROUP BY user_id
),
late_views AS (SELECT user_id, first_view FROM pair WHERE day >= DATE '2019-11-18' AND first_view IS NOT NULL),
visits AS (
    SELECT u.user_id, MIN(p.first_view) FILTER (WHERE p.first_view >= u.stalled_at + INTERVAL 1 HOUR
                                                  AND p.first_view <  u.stalled_at + INTERVAL 7 DAY) AS returned_at
    FROM per_user u JOIN late_views p ON p.user_id = u.user_id
    GROUP BY u.user_id
),
-- Outcome (ties in time go to the lower price, so reruns agree): bought a stalled product, or another product of the same category, within 7 days of the stalled cart
outcome AS (
    SELECT c.user_id, MIN(c.bought_time) AS recovered_at, MIN_BY(c.bought_price, (c.bought_time, c.bought_price)) AS recovered_price
    FROM cart_buys c SEMI JOIN stalled_carts s USING (user_id, product_id)
    WHERE c.is_late GROUP BY c.user_id
)
SELECT u.*, v.returned_at, o.recovered_at, o.recovered_price,
       COALESCE(f.first_buy_day < u.stalled_at::DATE, FALSE) AS bought_before
FROM per_user u LEFT JOIN visits v USING (user_id) LEFT JOIN outcome o USING (user_id) LEFT JOIN prior_buyers f USING (user_id);

-- name: return_opportunity
-- Grain: past-buyer flag, plus a total row.
SELECT CASE WHEN GROUPING(bought_before) = 1 THEN 'All' WHEN bought_before THEN 'Bought before' ELSE 'Never bought in the data' END AS user_group,
       COUNT(*) AS stalled_users, COUNT(returned_at) AS returned_users, COUNT(returned_at) / COUNT(*) AS return_rate,
       COUNT(*) FILTER (WHERE returned_at IS NOT NULL AND recovered_at >= returned_at) AS recovered_users,
       recovered_users / returned_users AS recovery_rate_among_returners,
       SUM(stalled_value) AS stalled_value, SUM(stalled_value) FILTER (WHERE returned_at IS NOT NULL) AS value_of_returners,
       SUM(stalled_value) FILTER (WHERE returned_at IS NOT NULL AND recovered_at IS NULL) AS value_returned_not_recovered,
       AVG(recovered_price) FILTER (WHERE returned_at IS NOT NULL) AS average_recovered_price,
       MEDIAN(date_diff('minute', stalled_at, returned_at)) / 60.0 AS median_hours_to_return
FROM stalled_users GROUP BY ROLLUP (bought_before) ORDER BY user_group;

-- name: return_content
-- A return is a view of any product. What did returning users look at in the rest of the 7 days: something they had carted, only its category, or neither?
-- Grain: group. `bought` follows return_opportunity; `bought_carted_product` is the part that bought a product they had carted, not a substitute.
WITH seen AS (
    SELECT u.user_id, BOOL_OR(s.product_id = e.product_id) AS saw_carted, BOOL_OR(s.category_id = e.category_id) AS saw_category
    FROM events e
    JOIN stalled_users u ON u.user_id = e.user_id AND e.event_time >= u.returned_at AND e.event_time < u.stalled_at + INTERVAL 7 DAY
    JOIN stalled_carts s ON s.user_id = e.user_id
    WHERE e.event_type = 'view' AND e.event_date >= DATE '2019-11-18' AND e.price > 0 AND e.user_session IS NOT NULL
    GROUP BY u.user_id
),
same_product AS (
    SELECT DISTINCT c.user_id
    FROM cart_buys c SEMI JOIN stalled_carts s USING (user_id, product_id) JOIN stalled_users u USING (user_id)
    WHERE c.is_late AND c.bought_product = c.product_id AND c.bought_time >= u.returned_at
)
SELECT CASE WHEN saw_carted THEN '1. Carted product' WHEN saw_category THEN '2. Same category only' ELSE '3. Neither' END AS looked_at,
       COUNT(*) AS users, COUNT(*) / SUM(COUNT(*)) OVER () AS share_of_returners,
       COUNT(*) FILTER (WHERE u.recovered_at >= u.returned_at) AS bought,
       COUNT(*) FILTER (WHERE u.recovered_at >= u.returned_at AND p.user_id IS NOT NULL) AS bought_carted_product
FROM seen JOIN stalled_users u USING (user_id) LEFT JOIN same_product p USING (user_id)
GROUP BY looked_at ORDER BY looked_at;

-- name: return_comparison
-- Is 59% high? The same return measure for users who viewed products on 18-23 November but carted and bought nothing on those days.
-- Their clock starts at their first view. They have shown less intent, so the gap is not an effect of carting.
WITH browsers AS (
    SELECT p.user_id, MIN(p.first_view) AS first_view
    FROM pair p ANTI JOIN (SELECT user_id FROM actions WHERE event_time >= TIMESTAMP '2019-11-18' AND event_time < TIMESTAMP '2019-11-24') a USING (user_id)
    WHERE p.first_view >= TIMESTAMP '2019-11-18' AND p.first_view < TIMESTAMP '2019-11-24'
    GROUP BY p.user_id
),
back AS (
    SELECT DISTINCT b.user_id
    FROM browsers b JOIN pair p ON p.user_id = b.user_id AND p.first_view >= b.first_view + INTERVAL 1 HOUR AND p.first_view < b.first_view + INTERVAL 7 DAY
    WHERE p.day >= DATE '2019-11-18'
)
SELECT 'Viewed, carted nothing' AS user_group, COUNT(*) AS users, COUNT(back.user_id) AS returned_users, returned_users / users AS return_rate
FROM browsers LEFT JOIN back USING (user_id);
