import streamlit as st

from ui import charts, components as ui, data
from ui.format import count, pct

r = data.results()
o, e = r["return_opportunity"][0], r["experiment"]
again = r["return_content"][0]["share_of_returners"]  # looked at a product they had carted
missed = o["returned_users"] - o["recovered_users"]
left, right = st.columns([1.65, 1], gap="large")
with left:
    ui.page_title("Most shoppers return after leaving a cart. Few of them buy.",
                  f"After leaving a cart for an hour, {pct(o['return_rate'])} returned to the store within a week, but only {pct(o['recovery_rate_among_returners'])} of those then bought. That return visit is the first place to test a fix.")
    ui.funnel([
        (f"{count(o['stalled_users'])} shoppers left a cart unbought for an hour", "Carts from 18–23 November",
         [ui.part("kept", o["returned_users"], "Came back within 7 days", f"{pct(o['return_rate'])} came back"), ui.part("ctx", o["stalled_users"] - o["returned_users"], "No return visit within 7 days", "Did not return")]),
        (f"{count(o['returned_users'])} came back", "",
         [ui.part("kept", o["recovered_users"], "Then bought", f"{pct(o['recovery_rate_among_returners'])} bought"), ui.part("lost", missed, "Came back and did not buy", f"{count(missed)} came back and did not buy")])])
    ui.text(f"“Came back” means viewing any product again. {pct(again)} of those who came back looked at a product they had carted. “Bought” means the carted product or another in its category, within 7 days of the cart.")
with right, st.container(key="panel_next"):
    ui.heading("Next action: test a saved-cart reminder", "Show returning shoppers their saved products, current prices and one checkout button.")
    st.html(f'<dl class="dl"><dt>Baseline</dt><dd>{pct(e["baseline"], 1)} buy</dd><dt>Worth detecting</dt><dd>5% relative lift, to {pct(e["baseline"] * 1.05, 1)}</dd>'
            f'<dt>Shoppers needed</dt><dd>{count(e["n_per_arm_5pct"])} per group</dd><dt>Status</dt><dd>Designed, not run</dd></dl>')
    with st.container(key="next_link"):
        st.page_link("views/experiment_lab.py", label="Open the experiment lab")

ui.gap()
ui.heading("What the data shows")
total, past, new, seen = data.select(), *(data.select(user_type=u) for u in ("Bought before", "New", "Visited before"))
cheap, dear = data.select(price_band="1. Under 50"), data.select(price_band="5. 500 and over")
speed = {t["band"]: t["share_of_purchases"] for t in r["time_to_purchase"]}
found = [
    ("Past buyers finish carts at twice the rate of earlier visitors who never bought",
     f"They buy {pct(past.rate)} of the products they cart. New shoppers buy {pct(new.rate)}, and earlier visitors who never bought buy {pct(seen.rate)}.", "customers", "See customers"),
    ("Expensive products are not where carts leak",
     f"At 500 and over, {pct(dear.rate)} of carted products are bought, against {pct(cheap.rate)} under 50. Product type alone predicts most of that gap. Instalment offers are not the place to start.", "product_and_price", "See product and price"),
    ("Carts are bought in minutes, or usually not at all",
     f"Of carts bought within a week, {pct(speed['5 minutes'])} are bought within 5 minutes and {pct(speed['1 hour'])} within an hour.", "cart_abandonment", "See cart abandonment"),
    ("More than half of carted products are left behind",
     f"{count(total.carted)} products reached a cart in the clean period. {pct(total.rate)} were bought in the same visit.", "funnel", "See the funnel")]
for pair in (found[:2], found[2:]):
    for col, (title, body, view, go) in zip(st.columns(2, gap="large"), pair):
        with col, st.container(key=f"go_{view}", gap="small"):
            st.html(f'<div class="fd"><b>{title}</b><p>{body}</p></div>')
            st.page_link(f"views/{view}.py", label=go)

ui.gap()
ui.heading("Most of the data cannot be used for cart analysis", "Share of purchases with a cart logged first, by day. If every cart were logged, this would be close to 100%.")
charts.coverage(data.coverage())
ui.legend(("kept", "Used for cart analysis"), ("ctx", "Not used"))
ui.note("<b>Before 8 November, fewer than 6 in 10 purchases had a logged cart.</b> On 15 November no purchases were recorded at all, and purchases spiked on the next two days. "
        "Cart results here use only the 19 clean days: 8–13 and 18–30 November.", warn=True)

ui.gap()
ui.heading("Scope")
q = r["quality"]["volume_checks"][0]
rate = {c["unit"]: c["conversion"] for c in r["conversion"] if c["period"] == "clean"}
st.html(f'<div class="facts"><span><b>{q["event_rows"] / 1e6:.1f} million</b> events</span><span><b>{q["users"] / 1e6:.1f} million</b> shoppers</span><span><b>61</b> days, of which <b>19</b> are clean for carts</span>'
        f'<span><b>{pct(rate["session"], 1)}</b> of visits include a purchase</span><span><b>{pct(rate["user"], 1)}</b> of shoppers buy</span></div>')
ui.text("The two purchase rates cover the 19 clean days. The data shows where shoppers leave, not why.")
