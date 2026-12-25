# Where the cart leaks

**Khushi Jain** · E-commerce product analytics case study: funnel analysis, opportunity sizing and A/B test design · SQL (DuckDB), Python, Streamlit

**[Open the live app](https://where-the-cart-leaks-jnkhushi.streamlit.app)** · If it has been idle, press the wake-up button and allow about 30 seconds.

**Question.** Where does an online store lose the most purchases between viewing a product, adding it to the cart and buying it, what is that worth, and
what should the product team test first?

**Answer.** Test a saved-cart reminder shown when a shopper comes back. Of the shoppers who left a cart unbought for an hour, 59% returned to the store within a week, and only
18% of those bought. Do not start with instalment or price messaging for expensive products: they are not where carts leak.

The data is 110 million real clickstream events (views, carts and purchases) from a large multi-category e-commerce store, October and November 2019 ([REES46](docs/data_source.md)).
It shows where shoppers drop out, not why. The test is designed but has not been run.

![Overview page of the app: 59% of shoppers who left a cart returned to the store within a week, and 18% of those bought](reports/figures/app.png)

## What this project covers

| Area | What was done | Where to look |
|---|---|---|
| Data quality | Found the days when cart tracking can be trusted, and set the rules for every other problem | [Data-quality report](reports/data_quality.md) |
| Funnel analysis | Strict view, cart, purchase funnel by category, price, brand and customer segment | [SQL 02](sql/02_funnel_strict.sql), [SQL 03](sql/03_segment_funnel.sql) |
| Customer behaviour | Time to purchase, cart abandonment, return visits and 30-day repeat purchase by cohort | [SQL 04](sql/04_time_to_purchase_and_abandoned_cart.sql), [SQL 05](sql/05_cohorts_and_retention.sql) |
| Change over time | Split the October to November change into mix and conversion effects | [SQL 06](sql/06_october_november_mix_and_rates.sql) |
| Experiment design | Opportunity sizing, primary metric, sample size and event tracking for an A/B test | [Brief](reports/brief.md), [tracking specification](docs/tracking_spec.md) |

## The first finding was about the data

![Cart logging](reports/figures/tracking_break.png)

Until 8 November the store logged a cart for fewer than 6 in 10 purchases. A dashboard built on the raw months would report that cart-to-purchase
fell from 48% to 35%. Most of that is an artefact: leaving out 14–17 November, when recorded purchases fell to zero and then spiked, puts November back at 46%. All cart results below therefore use 8–13 and 18–30 November, when 96% to
99% of purchases have a logged cart. The [data-quality report](reports/data_quality.md) covers every other rule.

## Funnel analysis: where carts leak

![Segments](reports/figures/segments.png)

| Starting hypothesis | Result | Evidence (clean window, same session unless stated) |
|---|---|---|
| Expensive products leak more | **Not supported at the cart** | Products at 500 and over: 52% of carted products bought. Under 50: 35%. Product type alone predicts 16.0 of the 16.7 points between them, and within a type price makes little difference |
| Expensive carts hold more abandoned value | **Supported** | Products at 500 and over are 14% of carts and 50% of abandoned value (carts from 18–23 November, followed for 7 days) |
| New and returning users differ | **Supported, and the largest gap** | Bought before: 62%. New: 42%. Visited before but never bought: 30%. The gap to past buyers holds in every category |
| Missing brand or category goes with weaker conversion | **Supported as an association** | Products with no brand complete 8.5 points less often, or 6.6 points at the same category mix. Brand may stand in for other product differences |

**Most carts that get bought are bought quickly.** 83% of the purchases made within a week happen within 5 minutes of the cart, and 94% within an hour.

![Returns](reports/figures/returns.png)

**Returning to the store is not the same as returning for the cart.** A return here is a view of any product. Of the shoppers who returned, 52% looked at a product they had carted, 20% looked only at others in its
category, and 27% at neither. Among shoppers who viewed products but carted nothing, 38% also returned within a week. They show less intent, so that gap is not an effect of carting.

## Opportunity sizing: what it could be worth

Carts from 18–23 November left **25.5M** unbought after a week, excluding shoppers who bought a similar product instead. That is a ceiling, not lost revenue: people also use carts to
compare and save. The reachable part is the 48,377 shoppers who came back and still did not buy. The strongest case is the 22,582 of them who looked at a carted product again.

| If this share of them bought (scenario) | Extra buyers per week | Value per week | Lift needed in the test metric |
|---|---|---|---|
| 1% | 564 | 0.13M | 4.6% |
| 5% | 2,822 | 0.63M | 23.2% |
| 10% | 5,644 | 1.26M | 46.3% |
| 15% | 8,466 | 1.89M | 69.5% |

Value uses the average price of the purchases returning shoppers do make (223.21). The data does not state its currency. I would plan on the first row; the others need
unusually large lifts. The 4.6% lift in the first row is slightly below the 5% the test below is sized to detect, so detecting it reliably would take 34,478 shoppers per group.

## The proposed A/B test

![Summary of the proposed test](reports/figures/summary.png)

On the first return visit, show the saved cart with current prices and a checkout button. Split shoppers 50/50 by user. The primary metric is the share who buy a
carted product or one in the same category within 7 days, now 17.7%. Detecting a 5% relative lift needs **29,665 shoppers per group**. Traffic measured here (68,618
eligible shoppers a week) would supply that in under a week, but the test should run two full weeks. Late November is peak season, so re-measure first.
Full design in the [brief](reports/brief.md); events in the [tracking specification](docs/tracking_spec.md).

## Did conversion change in November?

![Decomposition](reports/figures/waterfall.png)

Using purchases by any path, which the logging change does not affect, conversion of viewed products fell from 2.49% to 2.06%. Almost all of it is lower conversion within the same category
and price band, not a different mix. This is a season comparison. Shoppers may have waited for the sale, and nothing here points to a product change.

## Limits

- No order ID, device, traffic source, location, currency, stock or delivery cost. The store may already show saved carts; the data cannot tell.
- User types describe who converts. They do not show that having bought before *causes* completion.
- "New" means not seen since 1 October. Longer histories are invisible, and early purchase cohorts look more loyal than they are.
- Cheap and expensive products are mostly different kinds of product: only 6% of carts under 50 are in a product type that also has at least 100 carts at 500 and over. Price and type cannot be fully separated.
- Return visits are measured on six clean days, 18–23 November.

## Explore the app

A Streamlit app with seven pages: overview, funnel, customers, cart abandonment, product and price, experiment lab, and SQL and method. Visitors can filter by date, category, price,
brand and customer type, change how long a return is counted, and size the test. The lab holds a design and calculators only, because the test has not been run.

```
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

The app reads the published results and six small summary tables (under 250 KB, no user or session IDs), so it needs no download or database.
`src/cartleaks/app_data.py` builds those tables and stops if any total differs from the published results.

## Read more

[Product analytics brief](reports/brief.md) ([PDF](reports/brief.pdf)) · [Metric dictionary](docs/metric_dictionary.md) · [Methodology](docs/methodology.md) ·
[Mixpanel mapping](docs/mixpanel_reconciliation.md) (guide only, not run) · [Tableau plan](docs/tableau_plan.md) (extracts ready, not published)

## Reproduce it

![Method](reports/figures/method.png)

Needs Python 3.12 and about 20 GB of free disk. The download is 4.6 GB. An earlier version completed a full run on a laptop with 8 GB of RAM.
The current version has not: after the latest changes its SQL files were run one at a time on data already converted, because memory was short.

```
python -m venv .venv
.venv\Scripts\activate              # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python run_all.py                   # download, convert, query, analyse, draw
python run_all.py --skip-build      # rerun the analysis on data already converted
python -m pytest
```

Set `CARTLEAKS_MEMORY` (default `2GB`) and `CARTLEAKS_THREADS` (default 4) to suit your machine.

| SQL file | Question |
|---|---|
| `00_build_base`, `00_data_quality` | Which records can be used? |
| `01_metric_definitions` | How do user and session conversion differ? |
| `02_funnel_strict` | How many viewed products reach the cart and are then bought, in order? |
| `03_segment_funnel` | Which categories, prices, brands and users leak most? |
| `04_time_to_purchase_and_abandoned_cart` | How fast do carts convert, what do the rest hold, and do shoppers return? |
| `05_cohorts_and_retention` | Do first-time buyers come back within 30 days? |
| `06_october_november_mix_and_rates` | Did shoppers change, or what they looked at? |
| `07_sensitivity_and_validation` | Do the findings survive other choices? |
| `08_app_extracts` | What are the smallest tables the app needs to filter results exactly? |
