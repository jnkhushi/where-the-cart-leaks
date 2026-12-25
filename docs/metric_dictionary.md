# Metric dictionary

## Rules that apply to every metric

- **Clean window:** 8–13 and 18–30 November 2019. All cart metrics use it unless stated. Before 8 November most purchases have no logged cart;
  14–17 November covers the outage, a day with no recorded purchases, and the sale-sized spike after it. Defined once, in `sql/01_metric_definitions.sql` (`window_days`).
- **Order of events:** view, then cart, then purchase. Timestamps have one-second resolution, so a tie counts as in order.
- **Excluded everywhere:** exact repeats of cart and purchase events, events priced at zero, events with no session ID, and users with more than
  500 views in one day. Counts are in the [data-quality report](../reports/data_quality.md).
- **Value** is in the currency of the data, which the publisher does not state.

## Three counting units, never mixed

| Unit | One count is | Use it for |
|---|---|---|
| Product in a session | One product in one session | Where products leak; the main unit here |
| Session | One `user_session` | Whether a visit led to a purchase |
| User | One `user_id` | Whether a person bought; experiment sizing |

The rates differ because people make several visits and look at several products. In the clean window, 5.1% of sessions but 8.7% of users include a purchase.
A user rate also grows with the length of the period, so user rates from periods of different length must not be compared.

## Definitions

| Metric | Numerator | Denominator | Unit | Window | Known limits |
|---|---|---|---|---|---|
| **Product-view count** | Rows with `event_type = 'view'` | – | Event | Any | The analysis counts viewed products per session, so repeat views of one product count once |
| **Cart-add count** | Distinct cart events | – | Event | Clean | Partly logged before 8 November |
| **Purchase count** | Distinct purchase events | – | Event | Any except 14–17 Nov | One event is one unit; there is no order ID |
| **User-level conversion** | Users with any purchase | Users with at least one view | User | Period | Grows with period length |
| **Session-level conversion** | Sessions with any purchase | Sessions with at least one view | Session | Period | A purchase in a later visit counts only for that visit |
| **View to cart** (strict) | Products carted at or after their first view | Products viewed | Product in a session | Same session | Clean window only |
| **Cart to purchase** (strict) | Of those, products bought at or after the cart | Products carted after a view | Product in a session | Same session | Misses later purchases; see 7-day rate |
| **Strict funnel conversion** | Products viewed, then carted, then bought | Products viewed | Product in a session | Same session | Excludes purchases without a logged cart |
| **View to purchase, any path** | Products viewed and bought, cart or not | Products viewed | Product in a session | Same session | The only funnel rate comparable between October and November |
| **Cart coverage** | Bought products with a cart logged before the purchase | Bought products | Product in a session | Day | Measures logging, not behaviour |
| **7-day cart completion** | Carted products bought by the same user within 7 days, any session | Products first carted 18–23 November | User and product | 7 days | Only days with full follow-up and no outage overlap |
| **Abandoned cart** | Carted products not bought within 7 days, and no other product of the same category bought from 1 day before to 7 days after | Same as above | User and product | 7 days | No cart-removal event, so removal cannot be seen |
| **Abandoned-cart GMV** | Sum of price at first cart, over abandoned carts | – | Currency | 7 days | One unit per product. A ceiling, not recoverable revenue |
| **Time to purchase** | Seconds from first cart to first later purchase | Carts bought within 7 days | User and product | 7 days | – |
| **Return rate after a stalled cart** | Users with a product view 1 hour to 7 days after the cart | Users with a cart unbought after 1 hour | User | 7 days | Counts a view of any product, not only the carted one. A product counts once per session, at its first view. No app or device information |
| **What returners viewed** | Returners who viewed a carted product; or only its category; or neither | Users who returned | User | From the return to 7 days after the cart | Later views count, not only the first visit |
| **Return rate without a cart** | Users with another product view 1 hour to 7 days after their first | Users who viewed on 18–23 November but neither carted nor bought on those days | User | 7 days | A reference level. These users show less intent, so the gap is not an effect of carting |
| **Expected completion by price band** | Sum of the average cart-to-purchase rate of each cart's product type | Products carted after a view, in the price band | Product in a session | Same session | Clean window. Credits product type with anything it shares with price |
| **Recovery rate among returners** | Of those, users who buy the product or another in its category, after returning | Users who returned | User | 7 days from the cart | Baseline for the proposed test |
| **Weekly first-purchase cohort** | Users grouped by the week (Monday start) of their first purchase in the data | – | User | From 1 October | Earlier history is unseen, so early cohorts include long-standing customers |
| **30-day repeat purchase rate** | Buyers with a purchase on a later day, 1–30 days after the first | Buyers in the cohort | User | 30 days | Reported only when every member has 30 days of follow-up |
| **Segment conversion rate** | Any rate above, within one segment value | The same denominator, within the segment | As above | As above | – |

## Segments

| Segment | Construction |
|---|---|
| Category | First part of `category_code`; missing codes are kept as "(none)" |
| Product type | `category_id`, finer than category (641 types have carts in the clean window). Used to separate price from the kind of product |
| Price band | Price when carted (or viewed): under 50, 50–100, 100–200, 200–500, 500 and over. The upper limit belongs to the next band |
| Brand tier | Top 5 brands by purchase value in the clean window; other named brands; no brand recorded |
| User type | On the day of the event. **Bought before:** purchased on an earlier day in the data. **Visited before:** seen on an earlier day, no purchase. **New:** not seen since 1 October, at least 38 days |
