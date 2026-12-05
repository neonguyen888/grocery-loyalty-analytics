"""Load the raw X5 CSVs into Postgres (schema `raw`), as-is, with COPY.

Usage: python src/load_postgres.py [data_dir]   (default data/raw; files may be .csv or .csv.gz)
Connection: standard PG* env vars (PGHOST, PGDATABASE, ...); defaults to localhost/grocery_loyalty.
"""
import gzip
import os
import sys
from pathlib import Path

import psycopg

# Column types for each raw file. The header must match these names exactly.
TABLES = {
    "clients": {
        "client_id": "text", "first_issue_date": "timestamp", "first_redeem_date": "timestamp",
        "age": "int", "gender": "text",
    },
    "uplift_train": {"client_id": "text", "treatment_flg": "int", "target": "int"},
    "purchases": {
        "client_id": "text", "transaction_id": "text", "transaction_datetime": "timestamp",
        "regular_points_received": "numeric", "express_points_received": "numeric",
        "regular_points_spent": "numeric", "express_points_spent": "numeric",
        "purchase_sum": "numeric", "store_id": "text", "product_id": "text",
        "product_quantity": "numeric", "trn_sum_from_iss": "numeric", "trn_sum_from_red": "numeric",
    },
}


def ensure_database() -> None:
    """Create the database on first run, so a bare Postgres server is enough."""
    db = os.environ.setdefault("PGDATABASE", "grocery_loyalty")
    with psycopg.connect(dbname="postgres", autocommit=True) as con:
        if not con.execute("select 1 from pg_database where datname = %s", [db]).fetchone():
            con.execute(f'create database "{db}"')


def load(con: psycopg.Connection, path: Path, table: str) -> int:
    cols = TABLES[table]
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        header = f.readline().strip().split(",")
        if header != list(cols):
            raise ValueError(f"{path.name}: unexpected header {header}")
        # cascade drops the dbt staging views on top; the next dbt build recreates them
        con.execute(f"drop table if exists raw.{table} cascade")
        con.execute(f"create table raw.{table} ({', '.join(f'{c} {t}' for c, t in cols.items())})")
        with con.cursor().copy(f"copy raw.{table} from stdin with (format csv)") as copy:
            while chunk := f.read(1 << 20):
                copy.write(chunk)
    return con.execute(f"select count(*) from raw.{table}").fetchone()[0]


def main(data_dir: Path) -> None:
    os.environ.setdefault("PGHOST", "localhost")
    ensure_database()
    with psycopg.connect() as con:
        con.execute("create schema if not exists raw")
        for table in TABLES:
            path = next(data_dir.glob(f"{table}.csv*"), None)
            if path is None:
                raise SystemExit(f"missing {table}.csv(.gz) in {data_dir}; run src/fetch_data.py first")
            print(f"raw.{table}: {load(con, path, table):,} rows", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw"))
