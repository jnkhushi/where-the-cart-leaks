# Where the cart leaks: product analytics brief

**Prepared by:** Khushi Jain · **Data:** REES46 multi-category store, October and November 2019 (portfolio case study)

## 1. Summary and decision

**Test a saved-cart reminder on the first return visit.** Shoppers who leave a cart mostly return to the store (59% within a week, typically after about 23 hours), but only 18% of those who
return buy. The biggest gap between groups is between past buyers, who buy 62% of what they cart, and earlier visitors who have never bought, who buy 30%.
Expensive products are not where carts leak.

The test needs 29,665 shoppers per group to detect a 5% relative lift. It has been designed, not run.

## 2. Business context

The store sells electronics, appliances, clothing and more. The product team wants to know where purchases are lost between view, cart and purchase, and which fix deserves the first test.
The data shows where shoppers drop out and which shoppers they are. It cannot show why.

## 3. How things are measured

- **Product in a session** is the main unit. A cart counts only after a view, and a purchase only after a cart, for the same product in the same session.
- **User and session rates are kept apart.** In the clean window 5.1% of sessions and 8.7% of users include a purchase.
- **Abandoned** means carted and not bought by the same user within 7 days, with no purchase of a similar product instead.

All formulas are in the metric dictionary.

## 4. Data quality

![Cart logging](figures/tracking_break.png)

Before 8 November, fewer than 6 in 10 purchases on any day have a logged cart. From that day nearly all do. On 15 November carts continue but no purchase is recorded, followed by a sale-sized
spike. Cart results therefore use only 8–13 and 18–30 November. This removes 42 of 61 days from cart analysis, and it is the most important decision in this brief: with the raw data, the team
would be chasing a fall from 48% to 35%. Leaving out 14–17 November alone puts November back at 46%, and October's rate covers only the carts that were logged.

Purchases are logged on every other day, so October and November can still be compared on purchases.

## 5. Where products are lost

| Step, clean window | Products | Rate |
|---|---|---|
| Viewed in a session | 21,430,661 | |
| Then added to the cart | 967,132 | 4.5% of viewed |
| Then bought in the same session | 434,595 | 44.9% of carted |

Most products are lost before the cart, which is normal browsing. The cart step is the better target: these shoppers have shown intent, and more than half of what they pick is not bought in that visit.

**Speed.** Of the carts bought within a week, 83% are bought within 5 minutes and 94% within an hour. Only 6% of them are bought later than that, which is why a cart unbought for an hour is treated as stalled here.

## 6. Which shoppers and products

![Segments](figures/segments.png)

- **Shopper history is the largest gap.** Bought before 62%, new 42%, visited before but never bought 30%. The difference between the first and last is 32.7 points (95% interval 32.3 to 33.0),
  and past buyers lead in every category.
- **Category:** electronics carts complete at 53%; every other category is between 35% and 43%.
- **Brand:** the top five brands complete at 53%, other brands at 39%, and products with no recorded brand at 37%.
- **Price:** 35% under 50, rising to 52% at 500 and over. Product type alone predicts most of this. If every cart completed at the average rate of its product type, the gap would be 16.0 points, against 16.7 observed.

**Repeat purchase.** Among buyers first seen in the four weeks with full follow-up, 32% to 42% bought again on another day within 30 days. The rate falls with each cohort. That is expected
even if nothing changed: the data starts on 1 October, so the first weeks collect the store's most frequent customers.

## 7. Testing the explanations

| Hypothesis | What would refute it | Result | Limits |
|---|---|---|---|
| H1. Expensive products leak more | Equal or higher completion at high prices | **Not supported at the cart.** 52% at 500 and over against 35% under 50. Within a product type, price quartiles usually differ by a few points, in no consistent direction. View-to-cart is lower at 500 and over (3.9% against 5.4% under 50), but does not fall steadily with price | Price bands differ in products; 76% of carts at 500 and over are smartphones. Only 6% of carts under 50 are in a product type that also has at least 100 carts at 500 and over, so price and type cannot be fully separated |
| H2. Expensive carts hold more of the abandoned value | A value share close to their share of carts | **Supported.** 14% of carts, 50% of abandoned value | Follows partly from arithmetic: expensive items are worth more |
| H3. New and returning users differ | Overlapping rates, or a gap that vanishes within category | **Supported.** Holds in every category for past buyers | Past buyers may simply have more intent. History before October is unseen |
| H4. Missing brand or category goes with weaker conversion | No gap at the same category mix | **Supported as an association.** 8.5 points for brand, 6.6 at the same category mix. Products with no category code complete at 37% | Unbranded products may differ in quality or stock |

The common idea of offering instalments on expensive carts rests on H1, so it is not where to start.

## 8. October against November

![Decomposition](figures/waterfall.png)

Conversion of viewed products, by any path, fell from 2.49% to 2.06%: 0.03 points from a different mix of products viewed and 0.39 points from lower conversion within the same category and price band.
The method weights each segment's change by its average share, so the two parts add up exactly.

The timing overlaps the build-up to the sale season. Shoppers may have browsed and waited. Including the sale days gives 2.03%, so leaving them out does not cause the fall. This is not evidence of a product problem.

## 9. What the leak is worth

![Abandoned value](figures/abandoned_value.png)

Carts from 18–23 November left 25.5M unbought after 7 days, in the data's unstated currency. **This is a ceiling.** Some of those carts were only wish lists or comparisons, and the data has no cart-removal event.

The reachable group is smaller: **48,377 shoppers who returned within a week and did not buy.**

A return is a view of any product, so it does not always mean interest in the cart:

| What returning shoppers viewed | Shoppers | Share | Bought |
|---|---|---|---|
| A product they had carted | 30,791 | 52% | 8,209 |
| Only its category | 11,889 | 20% | 2,228 |
| Neither | 16,135 | 27% | 1 |

The reminder has its strongest case among the 22,582 who looked at a carted product again and did not buy. Bought means the carted product or another in its category, so the last row is near zero almost by definition.
Of the 10,438 buyers, 5,948 bought a product they had carted. For scale, 38% of shoppers who viewed products but carted nothing also returned within a week. They show less intent, so the gap to 59% is not an effect of carting.

Value per week = shoppers × share won back × 7/6 (six days to a week) × 223.21 (average price of the purchases returning shoppers make)

| Share won back (scenario) | Extra buyers per week | Value per week | Relative lift this implies |
|---|---|---|---|
| 1% | 564 | 0.13M | 4.6% |
| 5% | 2,822 | 0.63M | 23.2% |
| 10% | 5,644 | 1.26M | 46.3% |
| 15% | 8,466 | 1.89M | 69.5% |

The first row implies a 4.6% lift, slightly below the 5% the test is sized to detect, so a test of 29,665 per group could miss it. Detecting 4.6% with the same power would take 34,478 per group. The other rows are included for scale and would be unusually good results. Peak-season traffic makes all of them optimistic for a normal month.

## 10. Recommendation

**Problem.** Shoppers return after leaving a cart, and most leave again without buying.

**Who.** Any user with a cart unbought for at least an hour who returns within 7 days. 77% of users with such a cart had not bought before in this data.

**Change.** On the first page of the return visit, show the saved products, their current prices and one button to check out. Dismissible, shown once.

**Why it is plausible.** Purchases happen fast when the cart is in front of the shopper, and return visits already happen, so no email or advert is needed. That is reasoning, not proof.

**Main risks.** The store may already show something similar. The card may bring forward purchases that would have happened anyway, or annoy people who are only browsing: 27% of returning shoppers looked at neither the carted product nor its category.

**Still unknown.** Why shoppers leave. Delivery cost, stock and checkout errors are not in the data. Five short user interviews and a check of the current return experience should come before building.

## 11. Experiment plan

| Item | Choice |
|---|---|
| Hypothesis | Showing the saved cart on the first return visit raises the share of shoppers who buy within 7 days |
| Unit | User. One person must not see both versions across visits |
| Eligible | At least one cart unbought for 1 hour, first return within 7 days, no similar product bought since |
| Control / treatment | Page as today / page with the saved-cart card |
| Primary metric | Share of exposed users who buy a carted product or one in the same category within 7 days. Baseline 17.7% |
| Guardrails | Average order value; purchases per user across all products (are sales moved, not added?); page load time |
| Test | Two-sided, 5% significance, 80% power, smallest relative lift 5% (17.7% to 18.6%) |
| Size | 29,665 per group. A 3% lift would need 81,782; a 10% lift 7,553 |
| Duration | 68,618 eligible users a week were measured. Two full weeks of enrolment to cover weekdays, plus 7 days of follow-up. Re-measure traffic outside peak season |
| Split check | Chi-square on exposed users per group; stop and investigate if p < 0.001 |
| No peeking | One analysis, after follow-up ends. Only guardrail alarms may stop it early |
| Decision | **Ship** if the 95% interval for the primary metric is above zero and average order value is not down by more than 3%. **Do not ship** otherwise. If the interval includes zero, report the largest effect it allows |

One subgroup is named in advance: users who have never bought. It is for learning only and cannot turn a failed test into a success.

The baseline here counts 7 days from the cart; the test counts 7 days from the return visit. The real baseline should be slightly higher, and an A/A week will set it.

## 12. Limits

- Observational data. It locates the leak; only the test can show whether the card helps.
- 19 clean days for cart rates, 6 for return visits, all in the weeks before and including Black Friday.
- No order, device, traffic-source, location, stock or delivery information.
- One store in 2019. The approach transfers; the numbers may not.
