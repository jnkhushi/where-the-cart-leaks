"""End-to-end run: download, verify, convert, query, analyse, draw.

python run_all.py                 everything
python run_all.py --skip-build    reuse the converted data and base tables; rerun the analysis only
"""
import argparse
import gzip
import json
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from cartleaks import analyse, app_data, charts, config as c, prepare  # noqa: E402


def download(name):
    path = c.RAW / name
    if not path.exists():
        c.RAW.mkdir(parents=True, exist_ok=True)
        part = path.with_suffix(".part")
        with urllib.request.urlopen(c.BASE_URL + name, timeout=120) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        with gzip.open(part) as f:  # reading to the end checks the archive's own CRC
            while f.read(1 << 24):
                pass
        part.rename(path)
    return path


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--skip-build", action="store_true")
    skip = args.parse_args().skip_build
    if not skip:
        log = {}
        for month, name in c.FILES.items():
            download(name)
            log[month] = prepare.convert(month)
            print(log[month], flush=True)
        (c.REPORTS / "load_log.json").write_text(json.dumps(log, indent=1, sort_keys=True) + "\n", newline="\n")
    analyse.main(analyse.run_sql(skip_build=skip))
    charts.build_all()
    app_data.build()
    print("Done: reports/results.json, reports/tableau/*.csv, reports/figures/*.png, reports/app_data/*.parquet")
