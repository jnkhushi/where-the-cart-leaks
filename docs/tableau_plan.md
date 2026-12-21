# Tableau dashboard plan

**Status:** data ready, dashboard not built. Publishing needs Tableau Public and an account. The extracts in `reports/tableau/` are aggregated, small and contain no user IDs.

| Question on the dashboard | View | File | Fields |
|---|---|---|---|
| Can I trust this period? | Line of cart coverage by day, with the clean window shaded | `daily.csv` | `day`, `cart_coverage`, `period` |
| Where do products leak? | Bars of cart-to-purchase by segment with interval lines; a parameter switches the dimension | `segment_funnel.csv` | `dimension`, `segment`, `rate`, `lo`, `hi`, `n_carted` |
| Where is the abandoned value? | Paired bars: share of carts and share of value by price band | `abandoned_by_price.csv` | `price_band`, `carts`, `abandoned_value` |
| What changed in November? | Table of share of views and conversion by category and price band, October beside November | `month_segment.csv` | `month`, `main_category`, `price_band`, `share_of_views`, `view_to_purchase` |
| Do buyers come back? | Heatmap of cohort by weeks since first purchase | `cohort_retention.csv` | `cohort_week`, `weeks_since`, `share_active`, `buyers` |
| Is one category still badly logged? | Small lines of coverage by category | `cart_coverage.csv` | `day`, `main_category`, `purchased_pairs`, `purchased_with_cart` |

## Build notes

- Put the trust question first. A viewer who skips it will read the October cart numbers as behaviour.
- Aggregate rates as `SUM(numerator) / SUM(denominator)`. Never average a rate column.
- Default every cart view to `period = "clean"`.
- Colours: blue for the point being made, grey for the rest.
- Do not add a currency symbol; the data does not state one.
