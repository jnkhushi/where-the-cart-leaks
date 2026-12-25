import pandas as pd
import streamlit as st

from ui import charts, components as ui, data, filters
from ui.format import PRICES, brand, count, label, pct, product_type

ui.page_title("Product and price", "The starting guess was that expensive products leak more. At the cart, the data does not support that.")
on = filters.bar("main_category", "user_type")
bands = [(p, data.select(price_band=p, **on)) for p in PRICES]
shown = [(label(p), f"{count(s.carted)} carted", s) for p, s in bands if s.enough]
if not shown:
    ui.too_few(data.select(**on))
    st.stop()
low, high = shown[0], shown[-1]
if len(shown) > 1 and high[2].lo > low[2].hi:
    title = f"Here, “{high[0].lower()}” completes more often than “{low[0].lower()}”"
elif len(shown) > 1 and high[2].hi < low[2].lo:
    title = f"Here, “{high[0].lower()}” completes less often than “{low[0].lower()}”"
else:
    title = "Here, the cheapest and dearest bands do not clearly differ"
left, right = st.columns([1.55, 1], gap="large")
with left:
    ui.heading(title, "Share of carted products bought in the same visit. Dashed line: this selection overall.")
    ui.intervals(shown, average=data.select(**on).rate)
with right:
    ui.heading("Before the cart, it is less simple", "Share of viewed products added to a cart")
    viewed = [(label(p), s.carted / s.viewed, pct(s.carted / s.viewed, 1), "") for p, s in bands if s.enough]
    ui.bars(viewed, kind="ctx")
    a, z = data.select(price_band=PRICES[0]), data.select(price_band=PRICES[-1])
    ui.note(f"Across all products, {pct(z.carted / z.viewed, 1)} of those at 500 and over are carted, against {pct(a.carted / a.viewed, 1)} under 50. The advantage of expensive products appears only after the cart.")

ui.gap()
r = data.results()
kinds = r["price_and_type"]
left, right = st.columns([1.55, 1], gap="large")
with left:
    ui.heading("Product type predicts most of the price pattern", "If every cart completed at the average rate of its product type, whatever its price. All categories and customers; filters do not apply.")
    ui.table(["Price", "Carted", "Bought in the same visit", "Expected from product type alone"],
             [[label(k["price_band"]), count(k["carted"]), pct(k["cart_to_purchase"], 1), pct(k["expected"], 1)] for k in kinds], bold=(2,))
with right:
    gap_seen, gap_type = (kinds[-1][k] - kinds[0][k] for k in ("cart_to_purchase", "expected"))
    ui.text(f"The dearest band completes {100 * gap_seen:.1f} points more often than the cheapest. Product type alone predicts {100 * gap_type:.1f} of them. For example, phones are expensive and convert well.")
    ui.note(f"<b>Price and type cannot be fully separated.</b> Only {pct(kinds[0]['share_in_shared_types'])} of carts under 50 are in a product type that also has at least 100 carts at 500 and over. "
            "Categories in the filter above are broad: electronics holds both phones and cheap headphones, so price still seems to matter there.")

ui.gap()
ui.heading("Within a product type, price matters little", "Each cart is ranked by price against others of the same product type, then totalled by category. Rows usually change by a few points, in no consistent direction. All customers. Categories with too few carts for four groups are left out.")
q = pd.DataFrame(r["price_within_category"]).pivot(index="main_category", columns="price_quartile", values=["cart_to_purchase", "carted"])
q = q.reindex(data.categories()).dropna()
ui.heat("Category", ["Cheapest quarter", "Second", "Third", "Dearest quarter"],
        [(label(k), [(row["cart_to_purchase"][i], f"{label(k)}\n{pct(row['cart_to_purchase'][i], 1)} of {count(row['carted'][i])} carted products") for i in (1, 2, 3, 4)]) for k, row in q.iterrows()])

ui.gap()
every = data.table("products")
p = data.keep(every, main_category=on["main_category"])
ui.heading("Individual products", f"{len(p)} products with at least 200 carts, all customers. Together, the {len(every)} such products are {pct(every.carted.sum() / data.select().carted)} of all carts. Product names are not in the data.")
if p.empty:
    ui.note("No product in this category was carted 200 times. Choose another category to see products.")
else:
    charts.products(p)
    ui.gap()
    ui.heading("Top ten" if len(p) > 10 else "Products")
    order = filters.switch("Order by", {"carted": "Most carted", "left": "Most left behind", "rate": "Lowest completion"}, "pick_order", hidden=True)
    p = p.assign(left=p.carted - p.bought, rate=p.bought / p.carted).sort_values(order, ascending=order == "rate").head(10)
    ui.table(["Product and ID", "Brand", "Price", "Carted", "Left behind", "Bought in the same visit"],
             [[f"{product_type(x.category_code)} <small>{x.product_id}</small>", brand(x.brand), count(x.price), count(x.carted), count(x.left), pct(x.rate)] for x in p.itertuples()], left=(1,), bold=(5,))
