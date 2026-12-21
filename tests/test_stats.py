"""Bootstrap, decomposition and power against closed forms and simulation."""
import numpy as np
import pandas as pd
import pytest
from scipy import stats as sps

from cartleaks import stats


def test_bootstrap_matches_binomial_error_when_each_user_has_one_trial():
    u = pd.DataFrame({"num": np.r_[np.ones(300), np.zeros(700)], "den": 1.0})
    point, draws = stats.boot_ratio(u, "num", "den", n_boot=6000)
    assert point == 0.3
    assert draws.std() == pytest.approx(np.sqrt(0.3 * 0.7 / 1000), rel=0.05)


def test_bootstrap_by_user_is_wider_when_users_repeat():
    # 200 users with 10 identical trials each hold the information of 200 trials, not 2,000.
    u = pd.DataFrame({"num": np.r_[np.full(60, 10), np.zeros(140)], "den": 10.0})
    _, draws = stats.boot_ratio(u, "num", "den", n_boot=6000)
    assert draws.std() == pytest.approx(np.sqrt(0.3 * 0.7 / 200), rel=0.06)


def test_weighted_cells_equal_one_row_per_user():
    cells = pd.DataFrame({"num": [1, 0], "den": [1, 1], "users": [30, 70]})
    rows = cells.loc[cells.index.repeat(cells.users)]
    a = stats.boot_ratio(cells, "num", "den", "users", rng=np.random.default_rng(1))[1]
    b = stats.boot_ratio(rows, "num", "den", rng=np.random.default_rng(1))[1]
    assert a == pytest.approx(b)


def frame(shares, rates, total=1000):
    den = np.array(shares) * total
    return pd.DataFrame({"seg": ["a", "b"], "num": den * rates, "den": den})


def test_decomposition_pure_mix_and_pure_rate():
    _, t = stats.decompose(frame([.5, .5], [.2, .4]), frame([.2, .8], [.2, .4]), "seg", "num", "den")
    assert (t["mix"], t["rate"]) == pytest.approx((0.06, 0))
    _, t = stats.decompose(frame([.5, .5], [.2, .4]), frame([.5, .5], [.3, .4]), "seg", "num", "den")
    assert (t["mix"], t["rate"]) == pytest.approx((0, 0.05))


def test_decomposition_always_adds_up():
    rng = np.random.default_rng(3)
    for _ in range(50):
        den, den2 = rng.integers(50, 900, 6), rng.integers(50, 900, 6)
        b = pd.DataFrame({"seg": range(6), "num": den * rng.random(6), "den": den})
        a = pd.DataFrame({"seg": range(6), "num": den2 * rng.random(6), "den": den2})
        _, t = stats.decompose(b, a, "seg", "num", "den")
        assert t["mix"] + t["rate"] == pytest.approx(t["change"])


def test_segment_missing_from_one_month_only_adds_mix():
    b = pd.DataFrame({"seg": ["a"], "num": [20.], "den": [100.]})
    parts, t = stats.decompose(b, frame([.5, .5], [.2, .4]), "seg", "num", "den")
    assert t["rate"] == pytest.approx(0) and t["mix"] == pytest.approx(0.1)


def test_power_reaches_its_target_in_simulation():
    n = stats.n_per_arm(0.4, 0.05)
    rng = np.random.default_rng(4)
    a, b = rng.binomial(n, 0.42, 6000) / n, rng.binomial(n, 0.40, 6000) / n
    z = (a - b) / np.sqrt(a * (1 - a) / n + b * (1 - b) / n)
    assert np.mean(abs(z) > sps.norm.ppf(0.975)) == pytest.approx(0.80, abs=0.02)
    with pytest.raises(ValueError):
        stats.n_per_arm(0.4, 0)
