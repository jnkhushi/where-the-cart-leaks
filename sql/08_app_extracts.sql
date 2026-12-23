-- Question: what are the smallest tables that still let a visitor filter the results exactly?
-- Reads the tables built by files 00-05 and changes no definition. No user or session ID leaves this file.
-- src/cartleaks/app_data.py writes the results to reports/app_data/ and stops if they disagree with reports/results.json.

-- name: app_users (per bucket)
-- Grain: user x clean-window span x segment labels. Counts of products viewed, carted and bought in strict order.
-- Python then totals this for every combination of filters, so each user is counted once per combination.
CREATE OR REPLACE TEMP TABLE app_users AS
SELECT CASE WHEN day < DATE '2019-11-14' THEN '8-13 Nov' WHEN day < DATE '2019-11-24' THEN '18-23 Nov' ELSE '24-30 Nov' END AS span,
       main_category, price_band, brand_tier, user_type, user_id,
       COUNT(*) FILTER (WHERE viewed)::INTEGER AS v, COUNT(*) FILTER (WHERE carted_strict)::INTEGER AS c,
       COUNT(*) FILTER (WHERE bought_strict)::INTEGER AS b
FROM segmented WHERE user_id % 8 = $b
GROUP BY ALL;

-- name: daily
-- Grain: clean day x segment labels. Products viewed, carted and bought in the same session.
SELECT day, main_category, price_band, brand_tier, user_type,
       COUNT(*) FILTER (WHERE viewed)::INTEGER AS viewed, COUNT(*) FILTER (WHERE carted_strict)::INTEGER AS carted,
       COUNT(*) FILTER (WHERE bought_strict)::INTEGER AS bought
FROM segmented GROUP BY ALL ORDER BY ALL;

-- name: products
-- Grain: product, for products carted at least 200 times in the clean window. Fewer carts give a rate too noisy to rank.
SELECT product_id, MIN(main_category) AS main_category, MIN(category_code) AS category_code, MIN(brand) AS brand,
       MEDIAN(price)::DOUBLE AS price, COUNT(*) FILTER (WHERE carted_strict)::INTEGER AS carted, COUNT(*) FILTER (WHERE bought_strict)::INTEGER AS bought
FROM segmented
WHERE product_id IN (SELECT product_id FROM segmented WHERE carted_strict GROUP BY product_id HAVING COUNT(*) >= 200)
GROUP BY product_id ORDER BY carted DESC, product_id;

-- name: returns
-- Grain: past-buyer flag x price band of the dearest stalled product x whole hours until the first return (missing = no return in 7 days).
-- `bought_after` follows return_opportunity in file 04: bought a carted product, or another in its category, after returning and within 7 days of the cart.
SELECT bought_before,
       CASE WHEN top_price < 50 THEN '1. Under 50' WHEN top_price < 100 THEN '2. 50-100' WHEN top_price < 200 THEN '3. 100-200'
            WHEN top_price < 500 THEN '4. 200-500' ELSE '5. 500 and over' END AS price_band,
       (date_diff('second', stalled_at, returned_at) // 3600)::INTEGER AS hours_to_return,
       COUNT(*)::INTEGER AS shoppers, COUNT(*) FILTER (WHERE returned_at IS NOT NULL AND recovered_at >= returned_at)::INTEGER AS bought_after
FROM stalled_users GROUP BY ALL ORDER BY ALL;

-- name: carts
-- Grain: category x price band x outcome after 7 days x time to purchase in 5-minute steps (0 = under 5 minutes).
SELECT COALESCE(split_part(category_code, '.', 1), '(none)') AS main_category,
       CASE WHEN price < 50 THEN '1. Under 50' WHEN price < 100 THEN '2. 50-100' WHEN price < 200 THEN '3. 100-200'
            WHEN price < 500 THEN '4. 200-500' ELSE '5. 500 and over' END AS price_band,
       outcome, (date_diff('second', carted_at, bought_at) // 300)::INTEGER AS five_minutes, COUNT(*)::INTEGER AS carts, SUM(price)::DOUBLE AS value
FROM carts_7d GROUP BY ALL ORDER BY ALL;

-- name: buying_days
-- Grain: number of days with a purchase, October and November (6 means 6 or more).
SELECT LEAST(days, 6)::INTEGER AS days, COUNT(*)::INTEGER AS buyers
FROM (SELECT user_id, COUNT(*) AS days FROM buyer_days GROUP BY user_id) GROUP BY ALL ORDER BY ALL;
