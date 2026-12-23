"""Paths and constants. Limits can be overridden with environment variables on other machines."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PARQUET = ROOT / "data" / "parquet"
TMP = ROOT / "data" / "tmp"
DB = ROOT / "data" / "cartleaks.duckdb"
SQL_DIR = ROOT / "sql"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
APP_DATA = REPORTS / "app_data"

BASE_URL = "https://data.rees46.com/datasets/marketplace/"
FILES = {"2019-10": "2019-Oct.csv.gz", "2019-11": "2019-Nov.csv.gz"}

MEMORY_LIMIT = os.environ.get("CARTLEAKS_MEMORY", "2GB")
THREADS = int(os.environ.get("CARTLEAKS_THREADS", "4"))
SEED = 20191001
CART_DAYS = 6  # return visits are measured on carts from 18-23 November
N_BOOT = 2_000
