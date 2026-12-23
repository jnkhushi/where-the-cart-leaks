"""Building blocks drawn as HTML: headings, the enlarging funnel, interval rows, bars and tables."""
from html import escape

import streamlit as st

from .format import count, pct


def page_title(title, lede):
    st.html(f'<h1 class="t1">{title}</h1><p class="lede">{lede}</p>')


def heading(title, sub=""):
    st.html(f'<h2 class="t2">{title}</h2>' + (f'<p class="sub">{sub}</p>' if sub else ""))


def gap():
    st.html('<div class="gap"></div>')


def text(body):
    st.html(f'<p class="sub">{body}</p>')


def note(body, warn=False):
    st.html(f'<p class="note{" warn" if warn else ""}">{body}</p>')


def tip(words, meaning):
    return f'<span class="tip" tabindex="0" data-tip="{escape(meaning)}">{words}</span>'


def part(kind, value, name, words):
    """A piece of a funnel bar. kind: kept, lost or ctx."""
    return dict(kind=kind, value=value, name=name, words=words)


def funnel(steps):
    """Each bar is 100% of the part of the bar above that carried on, so small steps stay readable.

    steps: list of (title, side text, [parts]); the first part of each step is the one that carries on.
    """
    out = []
    for i, (title, side, parts) in enumerate(steps):
        total = sum(p["value"] for p in parts)
        out.append(f'<div class="zl"><b>{title}</b><span>{side}</span></div><div class="zb">')
        for p in parts:
            share = p["value"] / total
            wide = "" if share > .3 else " mid" if share > .13 else " thin"
            hover = escape(f'{p["name"]}\n{count(p["value"])} ({pct(share, 1)})')
            out.append(f'<span class="{p["kind"]}{wide}" style="flex:{share:.5f} 1 0" tabindex="0" data-tip="{hover}"><em>{p["words"] if share > .13 else ""}</em></span>')
        out.append("</div>")
        if i < len(steps) - 1:
            on = parts[0]["value"] / total
            words = f'<b>{pct(on, 1)}</b> {parts[0]["name"][:1].lower() + parts[0]["name"][1:]}, enlarged below' if on <= .13 else ""
            out.append(f'<div class="zo"><div style="clip-path:polygon(0 0,{100 * on:.3f}% 0,100% 100%,0 100%)"></div><span style="left:{100 * on + 5:.2f}%">{words}</span></div>')
    st.html(f'<div class="zf">{"".join(out)}</div>')


def intervals(rows, average=None, header="Completed", unit="carted products"):
    """Rows of (label, small text, Step) with a dot, a 95% interval and the numbers."""
    top = 1.0 if any(r.hi > .8 for _, _, r in rows) else .8
    ticks = [t / 5 for t in range(int(top * 5) + 1)]
    grid = "".join(f'<i style="left:{100 * t / top:.2f}%"></i>' for t in ticks)
    mean = f'<i class="av" style="left:{100 * average / top:.2f}%"></i>' if average else ""
    body = []
    for name, small, r in rows:
        hover = escape(f"{name}: {pct(r.rate, 1)}\n95% interval {pct(r.lo, 1)} to {pct(r.hi, 1)}\n{count(r.carted)} {unit}")
        body.append(f'<div class="nm">{name}<small>{small}</small></div><div class="trk plot" tabindex="0" data-tip="{hover}">{grid}{mean}'
                    f'<u style="left:{100 * r.lo / top:.2f}%;width:{100 * (r.hi - r.lo) / top:.2f}%"></u><b style="left:{100 * r.rate / top:.2f}%"></b></div>'
                    f'<div class="r v">{pct(r.rate)}</div><div class="r ci">{pct(r.lo, 1)} to {pct(r.hi, 1)}</div>')
    axis = "".join(f'<span style="left:{100 * t / top:.2f}%">{pct(t)}</span>' for t in ticks)
    st.html(f'<div class="iv"><span class="h"></span><span class="h"></span><span class="h r">{header}</span><span class="h r">95% interval</span>'
            f'{"".join(body)}<span class="e"></span><div class="ax plot">{axis}</div></div>')


def bars(rows, top=None, kind="kept"):
    """Rows of (label, value, bold text, quiet text)."""
    top = top or max(v for _, v, _, _ in rows)
    st.html("".join(f'<div class="hb"><span>{n}</span><span class="t"><u class="{kind}" style="width:{100 * v / top:.2f}%"></u></span>'
                    f'<span class="r"><b>{b}</b>{f" <small>{q}</small>" if q else ""}</span></div>' for n, v, b, q in rows))


def table(head, rows, left=(), bold=(), wrap=()):
    """head: column names. left, bold and wrap: column positions."""
    cls = lambda i: " ".join(k for k, on in (("l", left), ("w", wrap)) if i in on)
    cell = lambda i, v: f'<td class="{cls(i)}">{f"<b>{v}</b>" if i in bold else v}</td>'
    top = f'<thead><tr>{"".join(f"<th class={chr(34)}{cls(i)}{chr(34)}>{h}</th>" for i, h in enumerate(head))}</tr></thead>' if head else ""
    st.html(f'<div class="sc" tabindex="0"><table class="tb">{top}<tbody>{"".join("<tr>" + "".join(cell(i, v) for i, v in enumerate(r)) + "</tr>" for r in rows)}</tbody></table></div>')


def heat(first, cols, rows, lo=.15, hi=.75):
    """rows: (label, [(rate, hover text) or None])."""
    def cell(x):
        if x is None:
            return '<td><span class="none">–</span></td>'
        mix = 8 + 72 * min(1, max(0, (x[0] - lo) / (hi - lo)))
        return f'<td><span tabindex="0" data-tip="{escape(x[1])}" style="background:color-mix(in srgb,var(--kept) {mix:.0f}%,var(--panel))">{pct(x[0])}</span></td>'
    st.html(f'<div class="sc" tabindex="0"><table class="tb heat"><thead><tr><th>{first}</th>{"".join(f"<th>{c}</th>" for c in cols)}</tr></thead>'
            f'<tbody>{"".join(f"<tr><td>{n}</td>" + "".join(map(cell, cells)) + "</tr>" for n, cells in rows)}</tbody></table></div>')


def legend(*items):
    st.html('<div class="lg">' + "".join(f'<span><i class="{k}"></i>{t}</span>' for k, t in items) + "</div>")


def figure(value, words):
    st.html(f'<div class="num">{value}</div><p class="sub">{words}</p>')


def too_few(step):
    note(f"<b>Too few carts for a reliable rate.</b> This selection has {count(step.carted)} carted products, and at least 100 are needed. Remove a filter to see results.", warn=True)
