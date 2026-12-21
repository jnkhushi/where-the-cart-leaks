"""Convert the raw CSV archives to typed Parquet, one folder per day. No row is dropped here."""
import json
import shutil
import sys
import time

import duckdb

from . import config as c

COLUMNS = """{'event_time': 'VARCHAR', 'event_type': 'VARCHAR', 'product_id': 'INTEGER', 'category_id': 'BIGINT',
  'category_code': 'VARCHAR', 'brand': 'VARCHAR', 'price': 'DECIMAL(10,2)', 'user_id': 'INTEGER', 'user_session': 'VARCHAR'}"""


def connect(path=":memory:", read_only=False):
    c.TMP.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path), read_only=read_only)
    con.execute(f"SET memory_limit='{c.MEMORY_LIMIT}'; SET threads={c.THREADS}; SET temp_directory='{c.TMP.as_posix()}'; "
                "SET preserve_insertion_order=false; SET enable_progress_bar=false; SET TimeZone='UTC'")
    return con


def convert(month):
    """One month of CSV to Parquet. A malformed row stops the load instead of being skipped."""
    start = time.time()
    for old in c.PARQUET.glob(f"event_date={month}-*"):
        shutil.rmtree(old)
    con = connect()
    con.execute(f"""
        COPY (
            SELECT strptime(event_time, '%Y-%m-%d %H:%M:%S UTC') AS event_time,
                   event_type, product_id, category_id, NULLIF(category_code, '') AS category_code,
                   NULLIF(brand, '') AS brand, price, user_id, CAST(NULLIF(user_session, '') AS UUID) AS user_session,
                   CAST(strptime(event_time, '%Y-%m-%d %H:%M:%S UTC') AS DATE) AS event_date
            FROM read_csv('{(c.RAW / c.FILES[month]).as_posix()}', header=true, columns={COLUMNS})
        ) TO '{c.PARQUET.as_posix()}' (FORMAT parquet, COMPRESSION zstd, PARTITION_BY (event_date), OVERWRITE_OR_IGNORE,
                                       FILENAME_PATTERN 'events_{{i}}')""")
    rows, first, last = con.execute(f"""
        SELECT COUNT(*), MIN(event_time), MAX(event_time)
        FROM read_parquet('{c.PARQUET.as_posix()}/event_date={month}-*/*.parquet')""").fetchone()
    files = list(c.PARQUET.glob(f"event_date={month}-*/*.parquet"))
    return dict(month=month, file=c.FILES[month], rows=rows, first_event=str(first), last_event=str(last),
                csv_gz_bytes=(c.RAW / c.FILES[month]).stat().st_size, parquet_bytes=sum(f.stat().st_size for f in files),
                parquet_files=len(files), days=len({f.parent.name for f in files}), seconds=round(time.time() - start, 1))


if __name__ == "__main__":
    log = c.REPORTS / "load_log.json"
    done = json.loads(log.read_text()) if log.exists() else {}
    for m in sys.argv[1:] or c.FILES:
        done[m] = convert(m)
        print(done[m], flush=True)
        log.write_text(json.dumps(done, indent=1, sort_keys=True) + "\n", newline="\n")
