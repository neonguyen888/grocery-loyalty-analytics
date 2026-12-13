"""Replay the purchases one day at a time, as if each day's data arrived overnight.

setup() moves the full load to replay.purchases_all and leaves raw.purchases empty.
load_day() copies one day back into raw.purchases. Airflow calls it once per day.

Usage: python src/replay.py setup | python src/replay.py load 2018-11-21
"""
import sys

import psycopg

DAY = "transaction_datetime >= %(day)s::date and transaction_datetime < %(day)s::date + 1"


def setup(con: psycopg.Connection) -> None:
    con.execute("create schema if not exists replay")
    # setup() tags the table it creates; an untagged raw.purchases is a fresh full load
    tag = con.execute("select obj_description('raw.purchases'::regclass)").fetchone()[0]
    if tag != "replay":
        # copy, not move: a moved table would take the dbt views built on it along
        con.execute("drop table if exists replay.purchases_all cascade")
        con.execute("create table replay.purchases_all as table raw.purchases")
        con.execute("create index on replay.purchases_all (transaction_datetime)")
    # cascade drops the dbt staging view; the next dbt build recreates it
    con.execute("drop table if exists raw.purchases cascade")
    con.execute("create table raw.purchases (like replay.purchases_all)")
    con.execute("create index on raw.purchases (transaction_datetime)")
    con.execute("comment on table raw.purchases is 'replay'")


def load_day(con: psycopg.Connection, day: str) -> int:
    """Copy one day into raw.purchases. Safe to rerun: the day is replaced, not appended."""
    con.execute(f"delete from raw.purchases where {DAY}", {"day": day})
    rows = con.execute(f"insert into raw.purchases select * from replay.purchases_all where {DAY}",
                       {"day": day}).rowcount
    if rows == 0:
        raise ValueError(f"{day}: no purchases in the replay source")
    return rows


if __name__ == "__main__":
    with psycopg.connect() as con:
        if sys.argv[1] == "setup":
            setup(con)
        else:
            print(f"{sys.argv[2]}: {load_day(con, sys.argv[2]):,} rows")
