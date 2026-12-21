-- Question: do the main findings survive different reasonable choices, and do the tables agree with each other?

-- name: sensitivity
-- Grain: scenario x price group. Same strict cart-to-purchase rate, computed under each alternative choice.
WITH long_sessions AS (
    SELECT user_session FROM pair JOIN window_days USING (day) WHERE period IN ('clean', 'outage_and_sale')
    GROUP BY user_session
    HAVING MAX(GREATEST(first_view, first_cart, first_purchase)) - MIN(LEAST(first_view, first_cart, first_purchase)) > INTERVAL 24 HOUR
),
base AS (
    SELECT p.*, w.period, p.price < 100 AS is_low, p.user_session IN (SELECT user_session FROM long_sessions) AS is_long
    FROM pair p JOIN window_days w USING (day) WHERE p.first_cart IS NOT NULL
),
scenario AS (
    SELECT '1. Main analysis' AS scenario, is_low, bought_strict AS bought FROM base WHERE period = 'clean' AND carted_strict
    UNION ALL SELECT '2. Drop Black Friday (29 Nov)', is_low, bought_strict FROM base WHERE period = 'clean' AND carted_strict AND day <> DATE '2019-11-29'
    UNION ALL SELECT '3. Drop sessions over 24 hours', is_low, bought_strict FROM base WHERE period = 'clean' AND carted_strict AND NOT is_long
    UNION ALL SELECT '4. Count carts with no logged view', is_low, purchase_after_cart IS NOT NULL FROM base WHERE period = 'clean'
    UNION ALL SELECT '5. Keep the 14-17 Nov outage and sale', is_low, bought_strict FROM base WHERE period IN ('clean', 'outage_and_sale') AND carted_strict
    UNION ALL SELECT '6. October (partial cart logging)', is_low, bought_strict FROM base WHERE period = 'october' AND carted_strict
)
SELECT scenario, COUNT(*) AS carted, AVG(bought::INT) AS cart_to_purchase,
       AVG(bought::INT) FILTER (WHERE is_low) AS under_100, AVG(bought::INT) FILTER (WHERE NOT is_low) AS from_100
FROM scenario GROUP BY scenario ORDER BY scenario;

-- name: validation
-- Every `problems` value must be 0. The tests fail if one is not.
SELECT 'pair has one row per user, session and product' AS rule,
       (SELECT COUNT(*) FROM (SELECT 1 FROM pair_actions GROUP BY user_id, user_session, product_id HAVING COUNT(*) > 1)) AS problems
UNION ALL SELECT 'strict purchase without strict cart', (SELECT COUNT(*) FROM pair WHERE bought_strict AND NOT carted_strict)
UNION ALL SELECT 'strict cart without view', (SELECT COUNT(*) FROM pair WHERE carted_strict AND NOT viewed)
UNION ALL SELECT 'purchase dated before its cart', (SELECT COUNT(*) FROM pair WHERE purchase_after_cart < first_cart)
UNION ALL SELECT 'pairs lost between pair_actions and pair',
       (SELECT ABS((SELECT COUNT(*) FROM pair_actions) - (SELECT COUNT(*) FROM pair WHERE first_cart IS NOT NULL OR first_purchase IS NOT NULL)))
UNION ALL SELECT 'purchased units differ from purchase events',
       (SELECT ABS((SELECT SUM(units_bought) FROM pair_actions) - (SELECT COUNT(*) FROM actions WHERE event_type = 'purchase')))::BIGINT
UNION ALL SELECT 'segment rows differ from clean-window rows',
       (SELECT ABS((SELECT COUNT(*) FROM segmented) - (SELECT COUNT(*) FROM pair JOIN window_days USING (day) WHERE period = 'clean')));
