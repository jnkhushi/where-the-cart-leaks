"""Funnel ordering, exclusions and cohorts on events with known answers."""
import datetime as dt
import itertools

import pytest

from cartleaks import db
from conftest import event, make_db


def funnel(rows):
    con = make_db(rows)
    db.run_file(con, "02_funnel_strict.sql")
    return con


def pair(con, session_user):
    row = con.execute("SELECT viewed, carted_strict, bought_strict, bought_any, seconds_from_last_cart FROM pair WHERE user_id = ?", [session_user])
    return row.fetchall()


def test_complete_journey_counts_once():
    con = funnel([event("2019-11-20 10:00:00", "view", 1, 1, "s1"), event("2019-11-20 10:01:00", "cart", 1, 1, "s1"),
                  event("2019-11-20 10:05:00", "purchase", 1, 1, "s1")])
    assert pair(con, 1) == [(True, True, True, True, 240)]


def test_purchase_before_cart_is_not_a_cart_conversion():
    con = funnel([event("2019-11-20 10:00:00", "view", 1, 1, "s1"), event("2019-11-20 10:01:00", "purchase", 1, 1, "s1"),
                  event("2019-11-20 10:05:00", "cart", 1, 1, "s1")])
    assert pair(con, 1) == [(True, True, False, True, None)]


def test_purchase_of_another_product_or_session_does_not_count():
    con = funnel([event("2019-11-20 10:00:00", "view", 1, 1, "s1"), event("2019-11-20 10:01:00", "cart", 1, 1, "s1"),
                  event("2019-11-20 10:05:00", "purchase", 2, 1, "s1"), event("2019-11-20 18:00:00", "purchase", 1, 1, "s2")])
    assert con.execute("SELECT COUNT(*) FROM pair WHERE bought_strict").fetchone()[0] == 0


def test_purchase_without_cart_is_kept_but_not_strict():
    con = funnel([event("2019-11-20 10:00:00", "view", 1, 1, "s1"), event("2019-11-20 10:05:00", "purchase", 1, 1, "s1")])
    assert pair(con, 1) == [(True, False, False, True, None)]


def test_same_second_cart_and_purchase_is_in_order():
    con = funnel([event("2019-11-20 10:00:00", "view", 1, 1, "s1"), event("2019-11-20 10:01:00", "purchase", 1, 1, "s1"),
                  event("2019-11-20 10:01:00", "cart", 1, 1, "s1")])
    assert pair(con, 1) == [(True, True, True, True, 0)]


def test_time_uses_the_last_cart_before_the_purchase():
    con = funnel([event("2019-11-20 10:00:00", "view", 1, 1, "s1"), event("2019-11-20 10:01:00", "cart", 1, 1, "s1"),
                  event("2019-11-20 10:30:00", "cart", 1, 1, "s1"), event("2019-11-20 10:31:00", "purchase", 1, 1, "s1")])
    assert pair(con, 1)[0][4] == 60


def test_exclusions_zero_price_repeats_and_bots():
    rows = [event("2019-11-20 10:01:00", "cart", 1, 1, "s1")] * 3                       # exact repeats -> one
    rows += [event("2019-11-20 10:01:00", "cart", 2, 2, "s2", price=0)]                  # zero price -> dropped
    rows += [event(f"2019-11-20 {i // 60:02d}:{i % 60:02d}:00", "view", i, 9, "bot") for i in range(501)]
    rows += [event("2019-11-20 23:00:00", "purchase", 5, 9, "bot")]                      # bot purchase -> dropped
    rows += [event(f"2019-11-20 {i // 60:02d}:{i % 60:02d}:00", "view", i, 8, "keen") for i in range(500)]
    con = make_db(rows)
    assert con.execute("SELECT user_id FROM bot_users").fetchall() == [(9,)]
    assert con.execute("SELECT user_id, COUNT(*) FROM actions GROUP BY 1").fetchall() == [(1, 1)]


def test_units_are_counted_separately():
    # One user, two sessions, three viewed products, one bought after a cart.
    con = make_db([event("2019-11-20 10:00:00", "view", 1, 1, "s1"), event("2019-11-20 10:00:30", "view", 2, 1, "s1"),
                   event("2019-11-20 10:01:00", "cart", 1, 1, "s1"), event("2019-11-20 10:02:00", "purchase", 1, 1, "s1"),
                   event("2019-11-21 10:00:00", "view", 3, 1, "s2")])
    f = db.run_file(con, "02_funnel_strict.sql")["strict_funnel"].set_index("unit")
    assert f.viewed.to_dict() == {"product in a session": 3, "session": 2, "user": 1}
    assert f.bought_after_cart.to_dict() == {"product in a session": 1, "session": 1, "user": 1}


def test_repeat_rate_needs_a_later_day_and_full_follow_up():
    d = lambda day, user, s, p=1: event(f"{day} 10:00:00", "purchase", p, user, s)
    con = make_db([d("2019-10-01", 1, "a"), d("2019-10-31", 1, "b"),     # day 30: repeat
                   d("2019-10-01", 2, "c"), d("2019-11-01", 2, "d"),     # day 31: too late
                   d("2019-10-02", 3, "e"), d("2019-10-02", 3, "f", 2),  # same day: not a repeat
                   d("2019-11-15", 4, "g"), d("2019-11-20", 4, "h"),     # not enough follow-up
                   d("2019-11-30", 5, "i")])
    r = db.run_file(con, "05_cohorts_and_retention.sql")["repeat_rate_30d"].set_index("cohort_week")
    first = r.loc[r.index[0]]
    assert (first.first_time_buyers, first.repeat_buyers) == (3, 1)
    assert first.repeat_rate_30d == pytest.approx(1 / 3)
    late = r[r.index >= r.index[0] + dt.timedelta(days=40)]
    assert not late.has_full_30_days.any() and late.repeat_rate_30d.isna().all()


def stricter_return(rows):
    """Run the return-visit SQL on a stalled cart at 10:01 plus `rows`; return (returned users, recovered users)."""
    con = funnel([event("2019-11-20 10:00:00", "view", 1, 1, "s1"), event("2019-11-20 10:01:00", "cart", 1, 1, "s1"), *rows])
    db.run_file(con, "01_metric_definitions.sql")
    db.run_file(con, "03_segment_funnel.sql")
    db.run_file(con, "04_time_to_purchase_and_abandoned_cart.sql")
    r = db.run_file(con, "07_sensitivity_and_validation.sql", only=["return_definition"])["return_definition"].iloc[0]
    assert r.stalled_users == 1
    return r.returned_users, r.recovered_users


def test_stricter_return_does_not_depend_on_the_order_of_tied_events():
    # After a break, a view, a cart and a purchase share one second. The break came before all of them, however the rows are stored.
    tied = [event("2019-11-20 15:00:00", kind, 1, 1, "s2") for kind in ("view", "cart", "purchase")]
    assert {stricter_return(list(order)) for order in itertools.permutations(tied)} == {(1, 1)}


def test_stricter_return_counts_activity_in_an_earlier_second():
    # A cart one second before the view means there was no break before it. Sharing the view's second with another view changes nothing.
    cart, views = event("2019-11-20 14:59:59", "cart", 2, 1, "s2"), [event("2019-11-20 15:00:00", "view", p, 1, "s2") for p in (1, 2)]
    assert stricter_return([cart, *views]) == stricter_return([*views, cart]) == (0, 0)


def test_stricter_return_needs_a_view_and_a_full_30_minutes():
    # 29:59 after the last activity is not a break; 30:00 is. A cart alone after a break is not a return.
    early = [event("2019-11-20 14:59:59", "view", 1, 1, "s2")]
    before = event("2019-11-20 14:30:00", "cart", 2, 1, "s2")
    assert stricter_return([before, *early]) == (0, 0)
    assert stricter_return([before, event("2019-11-20 15:00:00", "view", 1, 1, "s2")]) == (1, 0)
    assert stricter_return([before]) == (0, 0)
