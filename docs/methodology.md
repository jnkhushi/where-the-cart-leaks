# Methodology

![Method](../reports/figures/method.png)

## Preparing 110 million events on a small laptop

The CSV archives (4.6 GB compressed) are read once as a stream and written to typed Parquet, one folder per day (1.9 GB). They are never unpacked or loaded into pandas. DuckDB then builds one small
table per grain, with a 2 GB memory limit, working through users in eight groups. Only aggregates reach Python. A row that does not match the schema stops the load instead of being skipped.

## Choosing the clean window

For each day: of the products bought, what share had a cart logged earlier in the same session? A store that logs every cart should be near 100%. Days from 8 November are, apart from 14–17 November, when purchases were
missing or far above normal. The window was chosen on this coverage measure, not on conversion results.

**Alternative considered:** correcting October by dividing by coverage. Rejected, because purchases with a logged cart may differ from those without.

## The strict funnel

For each product in each session: the first view, the first cart, and the first purchase at or after that cart. `MIN(...) FILTER` finds first times, `LAG` finds the event just before each purchase (for the cart-to-purchase
time), and `ROW_NUMBER` finds purchases that arrive with no earlier action. Buying a different product, or the same one in a later session, does not count as a strict conversion. The 7-day measure picks up later purchases.

## Intervals

- **Resampled unit: the user.** One person can cart many products, and those are not independent. Resampling products would make the intervals too narrow.
- 2,000 resamples, 95% percentile intervals, seed 20191001.
- Users with identical counts are grouped and drawn together (multinomial counts). This is the same bootstrap, but quick enough for millions of users. Tests check it against known formulas.
- The app also shows intervals for combined filters. Those use the usual formula for a ratio with users as clusters, from sums stored for each combination. For every published segment it lands within 0.4 points of the bootstrap ends, which a test checks.
- With this much data the intervals are narrow. The larger risk is bias, such as seasonality and what the logging misses, and no interval shows that.

## Splitting a change into mix and rate

With segment shares *w* and rates *r* in October (0) and November (1):

- mix effect of a segment = (w₁ − w₀) × (average of r₀ and r₁ − average overall rate)
- rate effect of a segment = (r₁ − r₀) × (average of w₀ and w₁)

They add up exactly to the change. Segments are category by price band. Using average weights avoids choosing one month as the reference. A finer split could move some of the change from rate to mix. User types are left out, because in early October almost
everyone looks new.

## Abandoned carts and returns

Carts from 18–23 November are used because they have 7 full days of follow-up and do not touch the outage. Purchases of another product in the same category, from 1 day before to 7 days after the cart, count as substitution, not abandonment. A cart is "stalled" if neither
it nor a substitute has been bought after one hour, because 94% of eventual purchases have happened by then. A return is any product view from 1 hour to 7 days after the first stalled cart.
Requiring a 30-minute break in activity before that view changes little: 59.1% return and 17.5% of them buy, against 59.2% and 17.7%.

**What a return means.** A return is a view of any product, not of the carted one. To find the return, each product counts once per session, at its first view, so seeing the same page again in the same session does not count as coming back. Views from the return until 7 days after the cart are sorted into three groups: a carted product, only its category, or neither. These groups were added after
the main analysis, to check the wording of the finding. Shoppers who looked at a carted product again bought more often, but they chose to look, so this does not show that a reminder would work.

**Reference level.** The same measure for shoppers who viewed products on 18–23 November but neither carted nor bought anything on those days, counted from their first view: 38% return. They differ in intent, so this is context and not a control group.

Timestamps are whole seconds, so events by one shopper in the same second have no recorded order. The stricter check treats them as one moment and measures the break back to the last earlier second.
A cart logged in the same second as a view therefore does not count as activity before that view. Putting tied events in funnel order (view, cart, purchase) gives the same answer for every shopper.

## Price and product type

Clean window (8–13 and 18–30 November), products carted after a view in the same session. Each cart is given the average completion of its product type (`category_id`). The average of those by price band is what type alone would predict. The method gives type the credit for anything the two share,
so it can overstate the role of type. The check from the other side is the price quartiles within each type, which are nearly flat. Few types contain both cheap and expensive products, so the data cannot fully separate them.
Main categories are broader than product types. Electronics holds phones and cheap headphones, so a filter on electronics still shows a price pattern.

## Scenario value

- extra buyers per week = shoppers who returned and did not buy × share won back × 7 ÷ 6, because the carts cover six days
- value per week = extra buyers per week × average price of the purchases returning shoppers make
- relative lift needed = shoppers won back ÷ returning shoppers who already buy

The analysis and the app use the same function and the unrounded average price (223.21 to two decimals). Figures are rounded only when shown, so a 1% share gives 125,978 a week in both.
In the app, the purchase value moves as a percentage of that average, and 0% is the published case. These are scenarios, not forecasts.

## Cohorts

A buyer joins the cohort of the first week they buy in the data. A repeat is a purchase on a later day, 1–30 days after. A cohort gets a rate only if its last member has 30 days of follow-up, which leaves four cohorts. The first starts on Monday 30 September but has data from 1 October only.

## Sample size

n per group = (1.96 + 0.84)² × (p₁(1 − p₁) + p₂(1 − p₂)) ÷ (p₂ − p₁)². A simulation in the tests confirms that this gives 80% power.
