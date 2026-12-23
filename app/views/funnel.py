import streamlit as st

from ui import charts, components as ui, data, filters
from ui.format import count, label, pct

ui.page_title("Conversion funnel", "Follow products from view to cart to purchase. Each bar enlarges the part of the bar above that carried on.")
on = filters.bar(*data.DIMS)
unit = filters.switch("Count", {"products": "Products", "shoppers": "Shoppers"}, "pick_unit")
s, people = data.select(unit, **on), unit == "shoppers"
if not s.enough:
    ui.too_few(data.select(**on))
    st.stop()
thing = "shoppers" if people else "products"
ui.funnel([
    (f"{count(s.viewed)} {'shoppers viewed a product' if people else 'products viewed'}", "One shopper counts once" if people else "One product in one visit counts once",
     [ui.part("kept", s.carted, "Added to the cart", f"{pct(s.carted / s.viewed, 1)} added to a cart"), ui.part("ctx", s.viewed - s.carted, "Viewed, not added to the cart", "Browsed only")]),
    (f"{count(s.carted)} {'added one to a cart' if people else 'added to the cart'}", "" if people else f"by {count(s.shoppers)} shoppers",
     [ui.part("kept", s.bought, "Bought in the same visit", f"{pct(s.rate, 1)} bought"),
      ui.part("lost", s.carted - s.bought, "Bought none of them in the same visit" if people else "Left in the cart", f"{count(s.carted - s.bought)} {'bought none in that visit' if people else 'left in the cart'}")])])
st.html(f'<div class="zc"><span><b>{pct(s.bought / s.viewed, 1)}</b> of {"these shoppers bought a product they had carted" if people else "viewed products were bought after a cart"}</span></div>')

ui.gap()
left, right = st.columns([1.55, 1], gap="large")
with left:
    ui.heading("Compare cart completion", ("Shoppers who bought at least one carted product in the same visit." if people else "Share of carted products bought in the same visit.") + " Dashed line: the selection above.")
    by = filters.switch("Compare by", {"user_type": "Customer type", "price_band": "Price", "main_category": "Category", "brand_tier": "Brand", "span": "Dates"}, "pick_by", hidden=True)
    rows = [(v, data.select(unit, **{**on, by: v})) for v in filters.values(by) if on[by] in (None, v)]
    ui.intervals([(label(v), f"{count(x.carted)} {'with a cart' if people else 'carted'}", x) for v, x in rows if x.enough], average=s.rate, unit="shoppers with a cart" if people else "carted products")
    if on[by]:
        ui.text(f"Only one row, because the {filters.NAMES[by].lower()} filter is set.")
    hidden = [label(v) for v, x in rows if not x.enough]
    if hidden:
        ui.text(f"Not shown, under 100 carts: {', '.join(hidden)}.")
with right:
    ui.heading("By day", "Carted products bought in the same visit. The gap is the outage and sale, 14–17 November.")
    charts.by_day(data.daily(**on))

ui.gap()
ui.heading("Why the period matters", "The same calculation on different days. Raw months would suggest a collapse that mostly did not happen.")
r = data.results()
s5 = {x["scenario"][0]: x for x in r["sensitivity"]}
nov = next(x for x in r["strict_funnel"] if x["month"] == "2019-11" and x["unit"].startswith("product"))
ui.table(["Days used", "Carted", "Bought in the same visit", "Can it be trusted?"], [
    ["19 clean days", count(s5["1"]["carted"]), pct(s5["1"]["cart_to_purchase"], 1), "Yes. 96% to 99% of purchases have a logged cart"],
    ["October, raw", count(s5["6"]["carted"]), pct(s5["6"]["cart_to_purchase"], 1), "No. Most purchases have no logged cart"],
    ["November, raw", count(nov["carted"]), pct(nov["bought_after_cart"] / nov["carted"], 1), "No. Includes partly logged days and the outage"]], left=(3,), bold=(2,), wrap=(3,))
with st.expander("How these numbers are calculated"):
    ui.text("The unit is one product in one visit (a session). A cart counts only if the product was viewed first. A purchase counts only if it follows the cart, for the same product in the same visit. "
            "Products bought in a later visit are on the Cart abandonment page. There is no checkout step in the data, so none is shown. Intervals allow for one shopper carting many products.")
