"""Uncertainty, decomposition and power. Small functions so each can be checked by hand."""
import math

import numpy as np
import pandas as pd
from scipy import stats as sps

from . import config as c


def boot_ratio(users, num, den, weight=None, n_boot=c.N_BOOT, rng=None):
    """Bootstrap sum(num)/sum(den), resampling USERS (one row per user or per group of identical users).

    `weight` is how many users share the same (num, den). Drawing n users with replacement equals
    drawing multinomial counts over the distinct (num, den) pairs, so millions of users stay cheap.
    """
    rng = rng or np.random.default_rng(c.SEED)
    d = pd.DataFrame({"num": np.asarray(users[num], float), "den": np.asarray(users[den], float),
                      "w": 1 if weight is None else np.asarray(users[weight])})
    d = d.groupby(["num", "den"], as_index=False).w.sum()
    n = int(d.w.sum())
    draws = np.empty(n_boot)
    for s in range(0, n_boot, 500):
        k = min(500, n_boot - s)
        counts = rng.multinomial(n, d.w / n, size=k)
        draws[s:s + k] = (counts @ d.num.to_numpy()) / (counts @ d.den.to_numpy())
    return float((d.num * d.w).sum() / (d.den * d.w).sum()), draws


def percentile_ci(draws, alpha=0.05):
    lo, hi = np.quantile(draws, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi)


def segment_rates(cells, keys, num, den, weight="users", n_boot=c.N_BOOT, seed=c.SEED):
    """Rate and 95% interval per segment from (segment, num, den, users) cells."""
    rng = np.random.default_rng(seed)
    rows, draws = [], {}
    for key, g in cells.groupby(keys, observed=True):
        point, dr = boot_ratio(g, num, den, weight, n_boot, rng)
        lo, hi = percentile_ci(dr)
        key = key if isinstance(key, tuple) else (key,)
        names = [keys] if isinstance(keys, str) else list(keys)
        rows.append({**dict(zip(names, key)), "users": int(g[weight].sum()), num: float((g[num] * g[weight]).sum()),
                     den: float((g[den] * g[weight]).sum()), "rate": point, "lo": lo, "hi": hi})
        draws[key if len(key) > 1 else key[0]] = dr
    return pd.DataFrame(rows), draws


def clustered_ratio(num, den, nn, nd, dd, z=1.959964):
    """Rate and 95% interval for sum(num)/sum(den) when each user contributes many products.

    nn, nd and dd are sums over users of num x num, num x den and den x den. This is the usual linear approximation
    for a ratio with users as clusters. It gives nearly the same interval as resampling users, without the user rows.
    """
    p = num / den
    half = z * math.sqrt(max(0.0, nn - 2 * p * nd + p * p * dd)) / den
    return p, max(0.0, p - half), min(1.0, p + half)


def decompose(before, after, seg, num, den):
    """Split a change in an overall rate into mix and rate effects (midpoint weights, no residual).

    overall = sum(share_s * rate_s)
    mix_s   = (share_after - share_before) * (average rate of s - average overall rate)
    rate_s  = (rate_after - rate_before) * average share of s
    """
    b, a = (d.set_index(seg)[[num, den]].astype(float) for d in (before, after))
    idx = b.index.union(a.index)
    b, a = b.reindex(idx, fill_value=0), a.reindex(idx, fill_value=0)
    wb, wa = b[den] / b[den].sum(), a[den] / a[den].sum()
    rb, ra = b[num] / b[den], a[num] / a[den]
    rb, ra = rb.fillna(ra), ra.fillna(rb)  # a segment missing from one month has no rate change, only mix
    overall_b, overall_a = b[num].sum() / b[den].sum(), a[num].sum() / a[den].sum()
    centre = (overall_b + overall_a) / 2
    out = pd.DataFrame({"share_before": wb, "share_after": wa, "rate_before": rb, "rate_after": ra,
                        "mix_effect": (wa - wb) * ((rb + ra) / 2 - centre), "rate_effect": (ra - rb) * (wb + wa) / 2})
    totals = dict(before=float(overall_b), after=float(overall_a), change=float(overall_a - overall_b),
                  mix=float(out.mix_effect.sum()), rate=float(out.rate_effect.sum()))
    return out.rename_axis(seg).reset_index(), totals


def scenario(not_recovered, recovered, share, value, days):
    """What winning back a share of returning shoppers would mean per week. An assumption, not a forecast."""
    extra = not_recovered * share * (7 / days)
    return dict(extra_buyers_per_week=extra, value_per_week=extra * value, implied_relative_lift=not_recovered * share / recovered)


def n_per_arm(p1, relative_lift, alpha=0.05, power=0.80):
    """Users per arm to detect a relative lift in a conversion rate, two-sided."""
    p2 = p1 * (1 + relative_lift)
    if not (0 < p1 < 1 and 0 < p2 < 1) or relative_lift == 0:
        raise ValueError("Rates must stay between 0 and 1 and the lift must not be zero.")
    z = sps.norm.ppf(1 - alpha / 2) + sps.norm.ppf(power)
    return math.ceil(z**2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p2 - p1) ** 2)
