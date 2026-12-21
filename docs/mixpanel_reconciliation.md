# Rebuilding these numbers in Mixpanel

**This is a written guide. No Mixpanel project was set up and no Mixpanel result is claimed.** It explains how to rebuild the SQL metrics there, and why a
first attempt would probably not match.

## Loading the data

| Raw field | Mixpanel field | Note |
|---|---|---|
| `event_type` | Event name: `Product Viewed`, `Cart Added`, `Purchase Completed` | |
| `event_time` | `time` | UTC. Set the project time zone to UTC before importing, or days will shift |
| `user_id` | `distinct_id` | |
| `user_session` | Property `session_key` | The store's own session ID, not Mixpanel's computed session |
| `product_id`, `category_code`, `brand`, `price` | Event properties | Leave missing values unset. The text "null" would become a segment |
| – | `$insert_id` | Hash of time, type, product, user and session. Mixpanel uses it to drop repeats |

A sample is enough for reconciliation. Take **all events of a random 1% of users**, not 1% of events, because a funnel needs each user's full history.
Run the SQL on the same users.

## Funnel settings

| SQL definition | Mixpanel setting | If left at the default |
|---|---|---|
| Same product at each step | Hold property constant: `product_id` | Any cart followed by any purchase counts, so the rate is too high |
| Same session | Conversion window of one session, or hold `session_key` constant | A multi-day window adds later purchases |
| Counts products in sessions | Count: totals | Uniques counts users, which is a different metric |
| Tie in the same second counts as in order | No equivalent setting | Small differences are expected |
| Clean window | Dates 8–13 November and 18–30 November, as two reports | Including 14–17 November pulls the rate down sharply |

## Retention settings

| SQL definition | Mixpanel setting |
|---|---|
| First purchase in the data | First event `Purchase Completed`, filtered to first time ever. Imported history starts 1 October, so it has the same blind spot as the SQL |
| Repeat on a later day within 30 days | Return event `Purchase Completed`, "on or before" day 30, day 0 excluded |
| Weekly cohorts from Monday | Group by week; check that the project week starts on Monday |

## How to reconcile

1. Match raw counts by event and day. If these differ, stop: it is a time-zone or duplicate problem.
2. Match the user funnel without holding properties constant.
3. Add the product rule, then the session rule, and compare after each. The step where the gap opens names the cause.
4. Accept a difference of up to 1% of the rate and write down why. Larger gaps need an explanation before anyone uses the dashboard.
