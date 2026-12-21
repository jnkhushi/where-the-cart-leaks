"""Run the SQL files. Each file is a list of `-- name:` blocks; blocks marked `(per bucket)` run eight times."""
import time

from . import config as c
from .prepare import connect

BUCKETS = 8


def blocks(name):
    text = (c.SQL_DIR / name).read_text(encoding="utf-8")
    for part in text.split("-- name:")[1:]:
        label, sql = part.split("\n", 1)
        yield label.strip(), sql


def attach_events(con, pattern="*"):
    con.execute(f"""CREATE OR REPLACE VIEW events AS
        SELECT * FROM read_parquet('{c.PARQUET.as_posix()}/event_date={pattern}/*.parquet', hive_partitioning=true)""")


def run_file(con, name, verbose=False, only=None):
    """Run a file; return {block name: DataFrame} for blocks that produce rows."""
    out = {}
    for label, sql in blocks(name):
        if only and label not in only:
            continue
        start = time.time()
        if label.endswith("(per bucket)"):
            for b in range(BUCKETS):
                con.execute(sql, {"b": b})
        else:
            cur = con.execute(sql)
            if not sql_is_ddl(sql):
                out[label] = cur.df()
        if verbose:
            print(f"{name} | {label}: {time.time() - start:.1f}s", flush=True)
    return out


def sql_is_ddl(sql):
    body = "\n".join(line for line in sql.splitlines() if not line.strip().startswith("--")).strip().upper()
    return body.startswith(("CREATE", "INSERT", "DROP"))


def open_db(read_only=False):
    return connect(c.DB, read_only=read_only)
