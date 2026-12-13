"""Replay tests. Need a running Postgres (PGHOST etc.); they use their own database."""
import os
from pathlib import Path

import psycopg
import pytest

import load_postgres
import replay

DB = "grocery_loyalty_test"


@pytest.fixture
def con(monkeypatch):
    monkeypatch.setenv("PGDATABASE", DB)
    os.environ.setdefault("PGHOST", "localhost")
    load_postgres.main(Path(__file__).parent / "fixtures")  # fresh raw tables from the fixture
    with psycopg.connect(dbname=DB) as con:
        replay.setup(con)
        yield con


def count(con, table):
    return con.execute(f"select count(*) from {table}").fetchone()[0]


def test_setup_moves_purchases_aside_and_empties_raw(con):
    assert count(con, "replay.purchases_all") == 8
    assert count(con, "raw.purchases") == 0


def test_load_day_copies_only_that_day(con):
    assert replay.load_day(con, "2018-12-01") == 2
    assert count(con, "raw.purchases") == 2


def test_loading_a_day_twice_does_not_duplicate(con):
    replay.load_day(con, "2018-12-01")
    replay.load_day(con, "2018-12-01")
    assert count(con, "raw.purchases") == 2


def test_day_without_purchases_fails(con):
    with pytest.raises(ValueError, match="no purchases"):
        replay.load_day(con, "2018-12-02")


def test_setup_again_keeps_the_source(con):
    replay.load_day(con, "2018-12-01")
    replay.setup(con)  # raw is not a full load now, so the replay source must survive
    assert count(con, "replay.purchases_all") == 8
    assert count(con, "raw.purchases") == 0


def test_views_on_raw_purchases_do_not_follow_the_source(con):
    # a view built on the full load must not end up reading the replay source
    con.execute("create view raw.v as select * from raw.purchases")
    con.execute("comment on table raw.purchases is null")  # pretend it is a fresh full load
    replay.setup(con)
    assert con.execute("select to_regclass('raw.v')").fetchone()[0] is None
