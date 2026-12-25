"""Static figures. Every number comes from reports/results.json or the CSV extracts beside it."""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

from . import config as c

INK, MUTED, GRID, BLUE, ORANGE, GREY = "#191919", "#666666", "#e4e4e4", "#257de0", "#f47230", "#a3a3a3"

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10.5, "text.color": INK, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": INK, "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "axes.grid": True, "axes.grid.axis": "x", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "ytick.major.size": 0, "xtick.major.size": 0, "savefig.dpi": 170, "figure.facecolor": "white",
})


def _finish(fig, name, title, subtitle, top=0.86):
    h = fig.get_figheight()
    fig.text(0.012, 1 - 0.08 / h, title, fontsize=14, fontweight="semibold", va="top")
    fig.text(0.012, 1 - 0.42 / h, subtitle, fontsize=10, color=MUTED, va="top")
    fig.tight_layout(rect=(0, 0, 1, top))
    c.FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(c.FIGURES / f"{name}.png")
    plt.close(fig)


def pct(v, d=0):
    return f"{v * 100:.{d}f}%"


def tracking_break(r):
    d = pd.read_csv(c.REPORTS / "tableau" / "daily.csv", parse_dates=["day"])
    fig, ax = plt.subplots(figsize=(10.5, 3.9))
    ax.axvspan(pd.Timestamp("2019-11-13 12:00"), pd.Timestamp("2019-11-17 12:00"), color="#f3f3f3", zorder=0)
    ax.plot(d.day, d.cart_coverage, color=BLUE, lw=2)
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.grid(axis="y"), ax.grid(axis="x", visible=False)
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.TU))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax.annotate("8 Nov: carts start being\nlogged for nearly every purchase", (pd.Timestamp("2019-11-08"), 0.99), xytext=(-14, -4),
                textcoords="offset points", ha="right", va="top", fontsize=10)
    ax.annotate("14–17 Nov: purchase\noutage, then sale", (pd.Timestamp("2019-11-15 12:00"), 0.08), ha="center", va="bottom", fontsize=10)
    _finish(fig, "tracking_break", "Carts were only partly logged until 8 November, so earlier cart funnels mislead",
            "Share of purchased products with a cart event before the purchase in the same session, by day.", 0.85)


def _bars(ax, labels, rates, lo, hi, color):
    y = range(len(labels))
    ax.barh(y, rates, height=0.5, color=color, zorder=2)
    ax.hlines(y, lo, hi, color=INK, lw=1.2, zorder=3)
    for i, (v, h) in enumerate(zip(rates, hi)):
        ax.annotate(pct(v), (h, i), xytext=(6, 0), textcoords="offset points", va="center")
    ax.set_yticks(list(y), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 0.78)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")


def segments(r):
    s = pd.DataFrame(r["segments"])
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.5))
    u = s[s.dimension == "user_type"].set_index("segment").loc[["Bought before", "New", "Visited before"]]
    _bars(axes[0], ["Bought before", "Not seen before", "Visited, never bought"], u.rate, u.lo, u.hi, [GREY, GREY, BLUE])
    p = s[s.dimension == "price_band"].sort_values("segment")
    _bars(axes[1], [x[3:] for x in p.segment], p.rate, p.lo, p.hi, GREY)
    axes[0].set_xlabel("Carted products bought in the same session")
    axes[1].set_xlabel("Same measure, by product price")
    _finish(fig, "segments", "Carts leak most among returning visitors who have never bought, not at high prices",
            "Clean window, 8–13 and 18–30 November. Thin lines: 95% intervals, resampling users.", 0.83)


def value(r):
    a = pd.DataFrame(r["abandoned_by_price"]).sort_values("price_band")
    a["cart_share"], a["value_share"] = a.carts / a.carts.sum(), a.abandoned_value / a.abandoned_value.sum()
    fig, ax = plt.subplots(figsize=(10.5, 3.6))
    y = pd.RangeIndex(len(a))
    ax.barh(y - 0.19, a.cart_share, height=0.34, color=GREY, label="Share of all carts")
    ax.barh(y + 0.19, a.value_share, height=0.34, color=BLUE, label="Share of abandoned value")
    for i, (x1, x2) in enumerate(zip(a.cart_share, a.value_share)):
        ax.annotate(pct(x1), (x1, i - 0.19), xytext=(5, 0), textcoords="offset points", va="center")
        ax.annotate(pct(x2), (x2, i + 0.19), xytext=(5, 0), textcoords="offset points", va="center")
    ax.set_yticks(y, [x[3:] for x in a.price_band])
    ax.invert_yaxis()
    ax.set_xticks([])
    ax.legend(loc="upper right", frameon=False)
    top = a.iloc[-1]
    _finish(fig, "abandoned_value", f"Products at 500 and over are {pct(top.cart_share)} of carts but {pct(top.value_share)} of abandoned value",
            "Carts from 18–23 November not bought within 7 days, by product price. Currency is not stated in the data.", 0.85)


def returns(r):
    o = pd.DataFrame(r["return_opportunity"]).set_index("user_group").loc["All"]
    steps = [("Left a cart unbought for an hour", o.stalled_users), ("Viewed products again within 7 days", o.returned_users),
             ("Came back and bought", o.recovered_users)]
    fig, ax = plt.subplots(figsize=(10.5, 2.9))
    ax.barh(range(3), [v for _, v in steps], height=0.5, color=["#84b9f3", "#338ced", "#1757ac"])
    notes = ["", f"{pct(o.return_rate)} of those who left", f"{pct(o.recovery_rate_among_returners)} of those who came back"]
    for i, ((_, v), n) in enumerate(zip(steps, notes)):
        ax.annotate(f"{v:,.0f}" + (f"   ({n})" if n else ""), (v, i), xytext=(6, 0), textcoords="offset points", va="center")
    ax.set_yticks(range(3), [s for s, _ in steps])
    ax.invert_yaxis()
    ax.set_xlim(0, o.stalled_users * 1.12)
    ax.set_xticks([])
    _finish(fig, "returns", "Most shoppers return to the store after leaving a cart, but few of them buy",
            "Users with carts from 18–23 November. A return is a view of any product. Bought: the carted product or another in its category.", 0.80)


def waterfall(r):
    t, m = r["decomposition"]["totals"], pd.DataFrame(r["decomposition"]["parts"])
    vals = [t["before"], t["mix"], t["rate"], t["after"]]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.9), width_ratios=[1, 1.15])
    ax = axes[0]
    start = [0, t["before"], t["before"] + t["mix"], 0]
    for i, (v, s) in enumerate(zip(vals, start)):
        ax.bar(i, v, bottom=s, width=0.5, color=GREY if i in (0, 3) else (BLUE if v > 0 else ORANGE))
        label = pct(v, 2) if i in (0, 3) else f"{v * 100:+.2f} pts".replace("-", "−")
        ax.annotate(label, (i, s + max(v, 0)), xytext=(0, 5), textcoords="offset points", ha="center")
    ax.set_xticks(range(4), ["October", "Product\nmix", "Conversion\nin segments", "November"], color=INK)
    ax.set_yticks([])
    ax.grid(False)
    ax.set_ylim(0, max(vals[0], vals[3]) * 1.15)
    ax.set_xlabel("Viewed products bought in the same session")
    ax = axes[1]
    g = m.groupby("main_category")[["mix_effect", "rate_effect"]].sum()
    g = g.loc[(g.mix_effect.abs() + g.rate_effect.abs()).nlargest(6).index]
    y = pd.RangeIndex(len(g))
    ax.barh(y - 0.18, g.mix_effect * 100, height=0.32, color=ORANGE, label="Mix")
    ax.barh(y + 0.18, g.rate_effect * 100, height=0.32, color=BLUE, label="Conversion within segment")
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_yticks(y, [x.replace("(none)", "No category code").capitalize() for x in g.index])
    ax.invert_yaxis()
    ax.set_xlabel("Contribution to the change (points)")
    ax.legend(loc="best", frameon=False, fontsize=9.5)
    down = t["change"] < 0
    lead = "mix" if abs(t["mix"]) > abs(t["rate"]) else "rate"
    words = {"mix": "because shoppers viewed different products", "rate": "within the same categories and prices"}
    _finish(fig, "waterfall", f"Conversion {'fell' if down else 'rose'} from {pct(t['before'], 2)} to {pct(t['after'], 2)} in November, {"almost all of it " if abs(t[lead]) > 0.9 * abs(t["change"]) else "mostly "}{words[lead]}",
            "Purchases by any path, so the cart-logging change does not affect this. 14–17 November excluded. Season is not separated.", 0.85)


def method(_):
    steps = [("Raw CSV", "2 archives\n110M events"), ("Parquet", "61 daily\npartitions"), ("DuckDB SQL", "funnel, segments,\ncohorts, checks"),
             ("Python", "intervals, split,\npower, charts"), ("Outputs", "brief, Tableau-ready\ntables"), ("Decision", "what to test\nfirst")]
    fig, ax = plt.subplots(figsize=(10.5, 1.9))
    ax.set_xlim(0, 6), ax.set_ylim(0, 1), ax.axis("off")
    for i, (t, d) in enumerate(steps):
        last = i == len(steps) - 1
        ax.add_patch(FancyBboxPatch((i + 0.09, 0.14), 0.78, 0.72, boxstyle="round,pad=0,rounding_size=0.04", fc=BLUE if last else "#f4f4f4", ec="none"))
        ax.text(i + 0.48, 0.66, t, ha="center", va="center", fontweight="semibold", fontsize=11, color="white" if last else INK)
        ax.text(i + 0.48, 0.38, d, ha="center", va="center", fontsize=9, color="white" if last else MUTED)
        if not last:
            ax.annotate("", (i + 1.07, 0.5), (i + 0.89, 0.5), arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.4))
    fig.tight_layout(pad=0.3)
    fig.savefig(c.FIGURES / "method.png")
    plt.close(fig)


def summary(r):
    """One-slide executive summary."""
    o = pd.DataFrame(r["return_opportunity"]).set_index("user_group").loc["All"]
    s = pd.DataFrame(r["segments"]).set_index("segment")
    ab, e = r["experiment"], pd.DataFrame(r["scenarios"]).set_index("recovery")
    fig = plt.figure(figsize=(12, 6.75))
    fig.text(0.045, 0.93, "Test a saved-cart reminder for shoppers who come back", fontsize=23, fontweight="semibold", va="top")
    fig.text(0.045, 0.85, "Shoppers who leave a cart usually return to the store within a week. When they do, most still don't buy.", fontsize=13, color=MUTED, va="top")
    cards = [(pct(s.loc["Visited before", "rate"]), "of products carted by returning visitors\nwho never bought are bought, against "
              + pct(s.loc["Bought before", "rate"]) + "\nfor past buyers"),
             (pct(o.return_rate), "of shoppers with a cart left for an hour\nreturn within 7 days, typically after\nabout "
              f"{o.median_hours_to_return:.0f} hours"),
             (pct(o.recovery_rate_among_returners), "of those who return buy the product\nor one like it")]
    for i, (big, small) in enumerate(cards):
        x = 0.045 + i * 0.31
        fig.text(x, 0.72, big, fontsize=40, fontweight="semibold", color=INK, va="top")
        fig.text(x, 0.575, small, fontsize=12, color=MUTED, va="top", linespacing=1.4)
    fig.add_artist(plt.Line2D([0.045, 0.955], [0.41, 0.41], color=GRID, lw=1.2))
    cols = [("What to build", "On the first return visit, show the saved\ncart with its current price and one tap\nto check out."),
            ("How to test it", f"Split returning shoppers 50/50 by user.\nDetecting a 5% relative lift needs {ab['n_per_arm_5pct']:,}\nper group. Run two full weeks, then\nwait 7 days."),
            ("What it could be worth", f"Winning back 1% of returners who don't\nbuy: about {e.loc[0.01, 'value_per_week'] / 1e6:.2f}M a week in the data's\ncurrency. 5% would be {e.loc[0.05, 'value_per_week'] / 1e6:.2f}M, but needs a\n{e.loc[0.05, 'implied_relative_lift']:.0%} lift. Scenarios, not forecasts.")]
    for i, (h, t) in enumerate(cols):
        x = 0.045 + i * 0.31
        fig.text(x, 0.365, h, fontsize=13.5, fontweight="semibold", va="top")
        fig.text(x, 0.305, t, fontsize=12, va="top", linespacing=1.45)
    fig.text(0.045, 0.035, "REES46 multi-category store, 8–13 and 18–30 November 2019. Earlier cart data is excluded because carts were only partly logged.\n"
             "Observational data: it shows where shoppers drop out, not why.", fontsize=9.5, color=MUTED)
    fig.savefig(c.FIGURES / "summary.png", dpi=150)
    plt.close(fig)


def build_all():
    r = json.loads((c.REPORTS / "results.json").read_text(encoding="utf-8"))
    for f in (tracking_break, segments, value, returns, waterfall, method, summary):
        f(r)


if __name__ == "__main__":
    build_all()
