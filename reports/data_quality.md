# Data-quality report

109,950,743 events from 5,316,649 users in 23,017,602 sessions, 1 October to 30 November 2019. All rows loaded; none were dropped at import.

## The finding that decides what can be analysed

![Cart coverage by day](figures/tracking_break.png)

If the store logs every cart, nearly every purchase should have a cart before it.

| Period | What the data shows | How it is used |
|---|---|---|
| 1 October – 7 November | Between 29% and 56% of purchases per day have a logged cart, moving in overnight steps while purchases stay level. In apparel it is almost none | Not used for any cart metric |
| **8–13 and 18–30 November** | 96% to 99% of purchases each day have a logged cart, and coverage is similar across categories | **Clean window for cart metrics** |
| 14 November | Carts double, few purchases follow | Excluded |
| 15 November | 319,340 carted products and **no purchases at all** | Excluded: purchases were not logged, or checkout was down |
| 16–17 November | Purchases reach more than 7 times a normal day on the 17th | Excluded: a sale, late-logged orders, or both |

The data cannot say whether the change on 8 November was a tracking fix or a new checkout flow, for example the end of a "buy now" button that
skipped the cart. Either way, cart rates before and after are not comparable. Taken at face value, the raw months show cart-to-purchase falling from 48% in October to
35% in November. Leaving out 14–17 November alone puts November back at 46%, so most of that fall is an artefact.

## Rules and what they affect

| Check | Records affected | Main analysis | Why |
|---|---|---|---|
| Exact repeated rows | 130,739 (0.12%) | Repeats of carts and purchases removed; repeated views do not matter, because a product counts once per session | Same user, session, product, type, price and second is most likely a double send |
| Price of zero | 256,761 (0.23%), none of them purchases | Excluded | No value can be assigned |
| Negative price | 0 | – | – |
| Price of 2,500 and over | 218,540 (0.20%) | Kept | The maximum is 2,574 in both months, so prices look capped rather than wrong |
| No session ID | 12 | Excluded | Cannot be placed in a funnel |
| More than 500 views in a day | 83 users, 172,914 events (0.16%) | Users excluded | Not plausible for a person; the cut-off is a judgement |
| Sessions longer than 24 hours | 38,168 sessions (0.17%) | Kept; tested | Session IDs can stay alive across visits. Removing them does not change the cart rate (44.9%) |
| Purchase without an earlier view in the session | 17,881 products (1.2% of bought products) | Outside the strict funnel; counted in purchase metrics | The view may be in another session |
| Purchase without an earlier cart in the session | 531,637 products (34%) | Outside the strict funnel | Mostly the logging gap above |
| No category code | 35,413,780 events (32%) | Kept as "(none)" | Too many to drop, and part of a hypothesis |
| No brand | 15,331,243 events (14%) | Kept as "No brand recorded" | Same |

## Do the choices change the answer?

Cart-to-purchase, same product and session:

| Choice | Overall | Under 100 | 100 and over |
|---|---|---|---|
| **Main analysis** | 44.9% | 36.7% | 50.0% |
| Drop Black Friday (29 November) | 44.9% | 36.6% | 50.1% |
| Drop sessions over 24 hours | 44.9% | 36.6% | 50.0% |
| Count carts with no logged view | 44.9% | 36.7% | 50.0% |
| Keep 14–17 November | 33.8% | 30.0% | 35.6% |
| October instead | 48.5% | 39.9% | 50.6% |

The ordering, cheaper products leaking more, holds in every row. The level moves only when the broken period or partly logged period is used.

## What the data does not contain

Order IDs, devices, traffic sources, locations, currency, cart removals, stock, delivery cost and checkout steps. None of these are guessed at.
