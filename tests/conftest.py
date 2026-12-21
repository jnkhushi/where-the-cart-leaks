"""A tiny hand-made event log where every right answer is known."""
import json
import uuid

import duckdb
import pandas as pd
import pytest

from cartleaks import config as c, db


def event(t, kind, product, user, session, price=100.0, category=1, code="electronics.phone", brand="acme"):
    ts = pd.Timestamp(t)
    return dict(event_time=ts, event_type=kind, product_id=product, category_id=category, category_code=code, brand=brand,
                price=price, user_id=user, user_session=str(uuid.uuid5(uuid.NAMESPACE_OID, session)), event_date=ts.date())


def make_db(rows):
    con = duckdb.connect()
    frame = pd.DataFrame(rows)
    con.register("frame", frame)
    con.execute("""CREATE TABLE events AS SELECT event_time, event_type, product_id::INTEGER AS product_id, category_id::BIGINT AS category_id,
        category_code, brand, price::DECIMAL(10,2) AS price, user_id::INTEGER AS user_id, user_session::UUID AS user_session,
        event_date::DATE AS event_date FROM frame""")
    db.run_file(con, "00_build_base.sql")
    return con


@pytest.fixture(scope="session")
def results():
    return json.loads((c.REPORTS / "results.json").read_text(encoding="utf-8"))
