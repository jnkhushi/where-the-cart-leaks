# Tracking specification: saved-cart reminder

**Status:** proposal. Nothing here has been built. It covers what the proposed test needs, and it fixes the gaps that made this analysis harder:
partial cart logging, no removal event, no order ID and no device or traffic source.

## The feature being measured

When a shopper returns with a cart left unbought for at least one hour, the first page shows a saved-cart card: the products, their current prices
and one button to check out. Control shoppers see the page as it is today.

## Properties on every event

| Property | Type | Required | Meaning |
|---|---|---|---|
| `event_id` | string (UUID) | yes | Created on the client once per event. The key for removing duplicates |
| `event_time` | string (ISO 8601, UTC, milliseconds) | yes | When it happened on the client |
| `received_time` | string (ISO 8601, UTC, milliseconds) | yes | Set by the server |
| `user_id` | integer | yes | Same ID as today's event stream |
| `session_id` | string (UUID) | yes | New after 30 minutes without activity |
| `platform` | string: `web`, `ios`, `android` | yes | Missing from today's data |
| `traffic_source` | string or null | yes | First touch of the session |
| `schema_version` | integer | yes | Starts at 1 |

## Events

| Event | Fires when | Extra properties |
|---|---|---|
| `experiment_assigned` | The server first evaluates an eligible user. Once per user | `experiment_id` string, `variant` string (`control` or `saved_cart_card`), `assigned_at` time |
| `experiment_exposed` | The first eligible page renders, **in both groups**. For control, at the point the card would have appeared. Once per user | `experiment_id`, `variant`, `stalled_product_ids` integer array, `stalled_cart_value` decimal, `hours_since_cart` decimal |
| `saved_cart_card_viewed` | At least half the card is on screen for one second | `product_ids` integer array |
| `saved_cart_card_clicked` | Any tap on the card | `action` string (`checkout`, `product`, `dismiss`), `product_id` integer or null |
| `cart_added` | The server confirms the add | `cart_id` string, `product_id` integer, `quantity` integer, `unit_price` decimal, `currency` string |
| `cart_removed` | The server confirms the removal | Same as `cart_added`, plus `reason` string (`user`, `out_of_stock`, `expired`) |
| `checkout_started` | The first checkout page loads | `cart_id`, `cart_value` decimal, `currency` |
| `order_completed` | Payment is confirmed, sent **by the server** | `order_id` string, `cart_id`, `items` array of `product_id`, `quantity`, `unit_price`; `order_value` decimal, `currency` |

## Assignment and exposure

- **Assignment** is by user: `hash(experiment_id + user_id) mod 100`; 0–49 is control, 50–99 is treatment. The same user always gets the same group.
- **Analysis includes every exposed user, by assigned group**, whether or not they noticed the card. Logging exposure for control is what makes the
  groups comparable. Without it, only treated users could be filtered to eligible ones.
- A user is exposed once. The 7-day outcome window starts at `experiment_exposed.event_time`.

## Duplicates and ordering

- The server keeps the first record per `event_id` and drops repeats. `order_completed` is also unique by `order_id`.
- Client retries reuse the same `event_id`.
- Order by `event_time`, then `received_time`. Millisecond times remove most of today's one-second ties.
- Events that arrive more than 24 hours late are kept and flagged `is_late`.
- If `event_time` is more than 10 minutes ahead of `received_time`, use `received_time` and flag `clock_corrected`.

## Example payloads

```json
{
  "event": "experiment_exposed",
  "event_id": "5b0f6d1e-6f0c-4b53-9a0a-2f3c7f0f7a11",
  "event_time": "2030-03-04T09:12:41.208Z",
  "received_time": "2030-03-04T09:12:41.390Z",
  "user_id": 100000001,
  "session_id": "0d6f3f4e-35c4-4f2a-8b2b-6f1f9d0f2c77",
  "platform": "web",
  "traffic_source": "direct",
  "schema_version": 1,
  "experiment_id": "saved_cart_card_v1",
  "variant": "control",
  "stalled_product_ids": [1004856, 4804056],
  "stalled_cart_value": 291.30,
  "hours_since_cart": 22.8
}
```

```json
{
  "event": "order_completed",
  "event_id": "c1c7a5b2-02ad-4a77-8a56-1f1f2a9f8e02",
  "event_time": "2030-03-04T09:19:03.511Z",
  "received_time": "2030-03-04T09:19:03.511Z",
  "user_id": 100000001,
  "session_id": "0d6f3f4e-35c4-4f2a-8b2b-6f1f9d0f2c77",
  "platform": "web",
  "traffic_source": "direct",
  "schema_version": 1,
  "order_id": "EX-000001",
  "cart_id": "ct_000001",
  "items": [{"product_id": 1004856, "quantity": 1, "unit_price": 131.00}],
  "order_value": 131.00,
  "currency": "XXX"
}
```

The values are made up to show the format.

## QA checklist, before launch

- [ ] Every purchase in staging has a `cart_added` first, or a documented direct-buy path. **Alert if daily cart coverage falls below 95%.**
- [ ] **Alert if orders are zero for one hour while carts continue.** This would have caught 15 November 2019.
- [ ] Control and treatment both log `experiment_exposed`, and at the same moment in the page load.
- [ ] One user on two devices gets the same variant.
- [ ] A replayed request creates no second event.
- [ ] `order_completed` totals match the payments ledger for one full day.
- [ ] Clearing the cart logs one `cart_removed` per product.
- [ ] Run one week with both groups seeing the current page (an A/A test). Group sizes should match and outcomes should not differ.
