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

-- name: return_definition
-- The main analysis calls any product view 1 hour to 7 days after the stalled cart a return. A stricter reading also requires
-- a real break: at least 30 minutes with no activity of any kind before that view. Do the two agree?
-- Ties: timestamps are whole seconds, so events by one user in the same second have no recorded order. They are treated as one
-- moment, and the break is measured back to the user's last earlier second. A cart logged in the same second as a view is
-- therefore not activity before that view. Ordering ties view, cart, purchase gives the same answer for every user.
WITH moments AS (                        -- one row per user and second, so the LAG below has no ties to break
    SELECT e.user_id, e.event_time, BOOL_OR(e.event_type = 'view') AS has_view
    FROM events e SEMI JOIN stalled_users s ON s.user_id = e.user_id
    WHERE e.event_date >= DATE '2019-11-17' AND e.price > 0
    GROUP BY e.user_id, e.event_time
),
activity AS (
    SELECT user_id, event_time, has_view, LAG(event_time) OVER (PARTITION BY user_id ORDER BY event_time) AS previous_time
    FROM moments
),
strict AS (
    SELECT s.user_id, MIN(a.event_time) AS returned_after_break
    FROM stalled_users s JOIN activity a ON a.user_id = s.user_id
     AND a.event_time >= s.stalled_at + INTERVAL 1 HOUR AND a.event_time < s.stalled_at + INTERVAL 7 DAY
    WHERE a.has_view AND (a.previous_time IS NULL OR a.event_time - a.previous_time >= INTERVAL 30 MINUTE)
    GROUP BY s.user_id
)
SELECT COUNT(*) AS stalled_users, COUNT(returned_after_break) AS returned_users,
       COUNT(*) FILTER (WHERE recovered_at >= returned_after_break) AS recovered_users,
       COUNT(returned_after_break) / COUNT(*) AS return_rate, recovered_users / returned_users AS recovery_rate_among_returners
FROM stalled_users LEFT JOIN strict USING (user_id);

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
