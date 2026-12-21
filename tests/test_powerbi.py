"""Power BI Desktop does not run on a Mac, so these catch what would break the report before it is opened."""
import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "powerbi"))
import build_pbip  # noqa: E402
import pbip  # noqa: E402


@pytest.fixture(scope="module")
def report():
    return {t.name: t for t in build_pbip.build_tables()}, build_pbip.build_pages()


def csv(name):
    return pd.read_csv(ROOT / "data" / "powerbi" / f"{name}.csv")


def projections(visual):
    return [p["field"] for role in visual["visual"].get("query", {}).get("queryState", {}).values() for p in role["projections"]]


def test_every_field_on_a_page_exists(report):
    tables, pages = report
    measures = {m[0] for m in tables["measures_calc"].measures}
    for page in pages:
        for v in page.visuals:
            for f in projections(v):
                if "Measure" in f:
                    assert f["Measure"]["Property"] in measures, (page.name, v["name"])
                else:
                    table = f["Column"]["Expression"]["SourceRef"]["Entity"]
                    assert f["Column"]["Property"] in {c.name for c in tables[table].cols}, (page.name, v["name"])


def test_every_name_used_in_dax_exists(report):
    tables, _ = report
    measures = {m[0] for m in tables["measures_calc"].measures}
    for name, dax, *_ in tables["measures_calc"].measures:
        for table, col in re.findall(r"'([^']+)'\[([^\]]+)\]", dax):
            assert col in {c.name for c in tables[table].cols}, (name, table, col)
        for ref in re.findall(r"(?<!')\[([^\]]+)\]", dax):
            assert ref in measures, (name, ref)


def test_metrics_read_by_dax_are_exported(report):
    tables, _ = report
    used = set(re.findall(r"'Summary'\[Metric\] = \"(\w+)\"", " ".join(m[1] for m in tables["measures_calc"].measures)))
    assert used and used <= set(csv("summary").metric)


def test_names_do_not_clash(report):
    tables, pages = report
    pbip.check_names(list(tables.values()))
    for page in pages:
        names = [v["name"] for v in page.visuals]
        assert len(names) == len(set(names)), page.name


def test_visuals_stay_on_the_page(report):
    for page in report[1]:
        for v in page.visuals:
            p = v["position"]
            assert p["x"] >= 0 and p["y"] >= 0, (page.name, v["name"])
            assert p["x"] + p["width"] <= pbip.PAGE_W + 0.5 and p["y"] + p["height"] <= pbip.PAGE_H + 0.5, (page.name, v["name"])


def test_slicer_choices_are_in_the_profit_grid(report):
    grid, tables = csv("profit_grid"), report[0]
    for table, col in (("Budget Choice", "budget_pct"), ("Offer Choice", "offer_bps")):
        choices = {int(n) for n in re.findall(r", (\d+)}", tables[table].m_source)}
        assert len(choices) >= 5 and choices <= set(grid[col]), table


def test_numbers_typed_into_page_text_match_the_data(report):
    text = json.dumps([v["visual"] for page in report[1] for v in page.visuals])
    s, groups = csv("summary").set_index("metric").value, csv("groups").set_index("client_group")
    assert f"{s.test_members:,.0f} loyalty members" in text and f"{s.members:,.0f} loyalty members" in text
    assert f"under {s.break_even_offer:.1%} of the basket" in text
    assert f"over {s.days:.0f} days" in text and f"Sample ratio check: p = {s.srm_p:.2f}" in text
    off = groups.loc["Do not disturb"]
    assert f"Only {off.clients:,} members look put off" in text and off.low < 0 < off.high


def test_send_lists_share_colours_with_the_report_charts():
    import charts
    assert {k: v.upper() for k, v in build_pbip.LISTS.items()} == {k: v.upper() for k, v in charts.LISTS.items()}


def test_exports_hold_no_client_rows():
    for f in (ROOT / "data" / "powerbi").glob("*.csv"):
        assert "client_id" not in f.read_text().splitlines()[0], f.name
