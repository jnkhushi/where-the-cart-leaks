"""Interactive Plotly charts, coloured from the active theme."""
import math

import plotly.graph_objects as go
import streamlit as st

from .format import brand, count, pct, product_type
from .theme import token


def _show(fig, height, key, left=44, bottom=34):
    axis = dict(showgrid=False, zeroline=False, fixedrange=True, showline=False, ticks="outside", ticklen=7, tickcolor="rgba(0,0,0,0)", tickfont=dict(color=token("ink2"), size=12.5), title_font=dict(color=token("ink2"), size=13))
    fig.update_layout(height=height, margin=dict(l=left, r=12, t=8, b=bottom), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False,
                      font=dict(family="Archivo, sans-serif", color=token("ink2")), dragmode=False,
                      hoverlabel=dict(bgcolor=token("ink"), bordercolor=token("ink"), font=dict(color=token("bg"), family="Archivo, sans-serif", size=13), align="left"))
    fig.update_xaxes(**axis)
    fig.update_yaxes(**{**axis, "showgrid": True, "gridcolor": token("grid")})
    st.plotly_chart(fig, theme=None, width="stretch", key=key, config={"displayModeBar": False, "responsive": True})


def coverage(d):
    """Share of purchases with a cart logged first, by day. Clean days are green."""
    clean = d.period == "clean"
    words = [f"{t.day} {t:%B}<br>" + ("No purchases recorded" if v != v else f"{pct(v, 1)} of purchases have a logged cart") + ("<br>Used for cart analysis" if ok else "<br>Not used for cart analysis")
             for t, v, ok in zip(d.day, d.cart_coverage, clean)]
    fig = go.Figure(go.Bar(x=d.day, y=d.cart_coverage.fillna(0), marker_color=[token("kept") if k else token("ctx") for k in clean], hovertext=words, hoverinfo="text"))
    fig.update_layout(bargap=.16)
    fig.update_xaxes(tickvals=["2019-10-01", "2019-10-16", "2019-11-01", "2019-11-08", "2019-11-15", "2019-11-30"], ticktext=["1 Oct", "16 Oct", "1 Nov", "8 Nov", "15 Nov", "30 Nov"], tickangle=0)
    fig.update_yaxes(tickvals=[0, .5, 1], tickformat=".0%", range=[0, 1.03])
    _show(fig, 210, "coverage")


def by_day(d):
    """Completion by day. Days are drawn in separate runs, so no line crosses the excluded days."""
    fig = go.Figure()
    for run in (d[d.day < "2019-11-14"], d[d.day > "2019-11-17"]):
        run = run[run.carted > 0]
        words = [f"{t.day} November: {pct(b / k, 1)}<br>{count(k)} carted products" for t, k, b in zip(run.day, run.carted, run.bought)]
        fig.add_scatter(x=run.day, y=run.bought / run.carted, mode="lines+markers", line=dict(color=token("kept"), width=2.4), marker=dict(size=5), hovertext=words, hoverinfo="text")
    fig.add_vrect(x0="2019-11-13 12:00", x1="2019-11-17 12:00", fillcolor=token("grid"), opacity=.8, line_width=0, layer="below")
    top = max(.8, math.ceil((d.bought / d.carted.where(d.carted > 0)).max() * 5) / 5)
    fig.update_xaxes(tickvals=["2019-11-08", "2019-11-13", "2019-11-18", "2019-11-24", "2019-11-30"], ticktext=["8 Nov", "13", "18", "24", "30"], range=["2019-11-07 12:00", "2019-11-30 12:00"])
    fig.update_yaxes(tickformat=".0%", range=[0, top], dtick=.2)
    _show(fig, 270, "by_day")


def return_curve(hours, share, at):
    """Share of shoppers back by each hour, with the chosen window marked."""
    words = [f"Within {h} hours: {pct(s, 1)}" if h < 48 else f"Within {h / 24:.1f} days: {pct(s, 1)}" for h, s in zip(hours, share)]
    fig = go.Figure(go.Scatter(x=hours, y=share, mode="lines", line=dict(color=token("kept"), width=2.6), hovertext=words, hoverinfo="text"))
    fig.add_vline(x=at, line=dict(color=token("ink3"), dash="dash", width=1.4))
    fig.add_scatter(x=[at], y=[share[hours.index(at)]], mode="markers", marker=dict(size=12, color=token("ink")), hoverinfo="skip")
    fig.update_xaxes(tickvals=list(range(0, 169, 24)), ticktext=["0", *[str(d) for d in range(1, 8)]], title="Days since the cart was left", range=[0, 171])
    fig.update_yaxes(tickformat=".0%", range=[0, .8], dtick=.2)
    _show(fig, 300, "return_curve", bottom=48)


def products(d):
    """Price against completion, one circle per product, sized by carts."""
    words = [f"{brand(b)}, {product_type(k).lower()}<br>Price {count(p)}<br>{pct(n / c)} of {count(c)} carted were bought" for b, k, p, n, c in zip(d.brand, d.category_code, d.price, d.bought, d.carted)]
    fig = go.Figure(go.Scatter(x=d.price, y=d.bought / d.carted, mode="markers", hovertext=words, hoverinfo="text",
                               marker=dict(size=[6 + math.sqrt(c) / 7 for c in d.carted], color=token("kept"), opacity=.55, line=dict(color=token("bg"), width=.8))))
    fig.update_xaxes(type="log", tickvals=[5, 10, 20, 50, 100, 200, 500, 1000, 2000], ticktext=["5", "10", "20", "50", "100", "200", "500", "1,000", "2,000"], title="Price, log scale", range=[math.log10(4.5), math.log10(2700)])
    fig.update_yaxes(tickformat=".0%", range=[-.03, .8], tickvals=[0, .2, .4, .6, .8])
    _show(fig, 350, "products", bottom=48)


def sample_size(lifts, sizes, lift, size):
    fig = go.Figure(go.Scatter(x=lifts, y=sizes, mode="lines", line=dict(color=token("kept"), width=2.6), hovertext=[f"{x:g}% lift: {count(n)} per group" for x, n in zip(lifts, sizes)], hoverinfo="text"))
    fig.add_scatter(x=[lift], y=[size], mode="markers", marker=dict(size=12, color=token("ink")), hovertext=[f"{lift:g}% lift: {count(size)} per group"], hoverinfo="text")
    fig.update_xaxes(tickvals=[2, 5, 10, 15], ticktext=["2%", "5%", "10%", "15%"], title="Smallest relative lift worth detecting", range=[1.7, 15.3])
    fig.update_yaxes(tickformat="~s", rangemode="tozero", title="Shoppers per group", nticks=6)
    _show(fig, 320, "sample_size", left=64, bottom=48)
