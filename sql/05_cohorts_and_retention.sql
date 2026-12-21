-- Question: do first-time buyers come back, and is that changing by cohort?
-- Purchases only, so this file does not depend on the cart event being logged.
-- Limit: "first purchase" means first since 1 October 2019. Earlier history is not in the data, so early cohorts
-- contain long-standing customers. The two months cannot tell new customers from old ones.

-- name: buyer_days
-- Grain: user x day with a purchase. The file has no order ID, so a day stands in for an order.
CREATE OR REPLACE TABLE buyer_days AS
WITH daily AS (
    SELECT user_id, event_time::DATE AS buy_date, SUM(price) AS spend
    FROM actions
    WHERE event_type = 'purchase'
    GROUP BY user_id, event_time::DATE
)
SELECT user_id, buy_date, spend,
       ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY buy_date) AS buy_day_number,
       MIN(buy_date) OVER (PARTITION BY user_id)                  AS first_buy_date
FROM daily;

-- name: repeat_rate_30d
-- Grain: weekly cohort (weeks start on Monday). A repeat is a purchase on a later day, 1 to 30 days after the first.
-- Right-censoring: a buyer counts only if 30 full days are observed after the first purchase. A cohort whose week
-- extends past the last date with full follow-up is flagged incomplete and gets no rate.
WITH bounds AS (SELECT MAX(event_date) AS last_day FROM events WHERE event_type = 'purchase'),
per_user AS (
    SELECT user_id, MIN(first_buy_date) AS first_buy_date,
           MAX((buy_date BETWEEN first_buy_date + 1 AND first_buy_date + 30)::INT) AS repeated_30d
    FROM buyer_days GROUP BY user_id
)
SELECT date_trunc('week', first_buy_date)::DATE AS cohort_week,
       COUNT(*)                                 AS first_time_buyers,
       MAX(first_buy_date) + 30 <= ANY_VALUE(last_day) AS has_full_30_days,
       CASE WHEN has_full_30_days THEN SUM(repeated_30d) END                      AS repeat_buyers,
       CASE WHEN has_full_30_days THEN SUM(repeated_30d) * 1.0 / COUNT(*) END     AS repeat_rate_30d
FROM per_user CROSS JOIN bounds
GROUP BY cohort_week
ORDER BY cohort_week;

-- name: weekly_retention
-- Grain: cohort week x weeks since first purchase. Share of the cohort buying in that week.
-- Only weeks observed for every member of the cohort are returned.
WITH bounds AS (SELECT MAX(event_date) AS last_day FROM events WHERE event_type = 'purchase'),
size AS (
    SELECT date_trunc('week', first_buy_date)::DATE AS cohort_week, COUNT(DISTINCT user_id) AS buyers,
           MAX(first_buy_date) AS last_joiner
    FROM buyer_days GROUP BY 1
),
activity AS (
    SELECT date_trunc('week', first_buy_date)::DATE AS cohort_week,
           (buy_date - first_buy_date) // 7 AS weeks_since, COUNT(DISTINCT user_id) AS active
    FROM buyer_days WHERE buy_date > first_buy_date GROUP BY ALL
)
SELECT cohort_week, weeks_since, buyers, active, active * 1.0 / buyers AS share_active
FROM activity JOIN size USING (cohort_week) CROSS JOIN bounds
WHERE last_joiner + ((weeks_since + 1) * 7 - 1)::INTEGER <= last_day
ORDER BY cohort_week, weeks_since;
