-- Question: did shoppers convert differently in November, or did the mix of what they looked at change?
-- Metric: share of viewed products (per session) that were bought in the same session, by ANY path.
-- The cart step is left out on purpose: carts were only partly logged until 8 November, so any
-- October-November change in a cart metric measures the logging. Purchases were logged throughout, except 14-17 November,
-- which is removed. The split into mix and rate happens in src/cartleaks/stats.py (decompose).
-- November includes a sale season (Black Friday, 29 November). Nothing here separates season from product changes.

-- name: month_segment
-- Grain: month x main category x price band. share_of_views is the segment weight.
WITH base AS (
    SELECT CASE WHEN w.period = 'october' THEN 'october' ELSE 'november' END AS month, p.main_category,
           CASE WHEN p.price < 50 THEN '1. Under 50' WHEN p.price < 100 THEN '2. 50-100' WHEN p.price < 200 THEN '3. 100-200'
                WHEN p.price < 500 THEN '4. 200-500' ELSE '5. 500 and over' END AS price_band,
           p.bought_any
    FROM pair p JOIN window_days w USING (day)
    WHERE p.viewed AND w.period <> 'outage_and_sale'
)
SELECT month, main_category, price_band, COUNT(*) AS viewed, SUM(bought_any::INT) AS bought,
       COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY month) AS share_of_views,
       SUM(bought_any::INT) / COUNT(*) AS view_to_purchase
FROM base GROUP BY month, main_category, price_band ORDER BY ALL;

-- name: daily
-- Grain: day. Used for the tracking-break chart and the dashboard extract.
SELECT p.day, ANY_VALUE(w.period) AS period, COUNT(*) FILTER (WHERE viewed) AS viewed, COUNT(first_cart) AS carted, COUNT(first_purchase) AS bought,
       COUNT(purchase_after_cart) AS bought_after_cart, COUNT(purchase_after_cart) / NULLIF(COUNT(first_purchase), 0) AS cart_coverage,
       SUM(price) FILTER (WHERE bought_any) AS purchase_value
FROM pair p JOIN window_days w USING (day) GROUP BY p.day ORDER BY p.day;
