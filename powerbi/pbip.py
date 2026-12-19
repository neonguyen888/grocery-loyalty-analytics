"""Writes a Power BI Project (PBIP) as plain text: TMDL for the data model, PBIR JSON for the report.
Generic part, taken from my mortgage renewal project. Tables, measures and pages are in build_pbip.py.
"""
from __future__ import annotations

import json
import math
import shutil
import uuid
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

HERE = Path(__file__).resolve().parent
NAME = "GroceryLoyalty"
SM = HERE / f"{NAME}.SemanticModel"
RP = HERE / f"{NAME}.Report"
PAGE_W, PAGE_H = 1280, 720
# The public copy of data/powerbi, so the report refreshes on any machine. A local folder works too.
DEFAULT_DATA_FOLDER = "https://raw.githubusercontent.com/neonguyen888/grocery-loyalty-analytics/main/data/powerbi/"

C = {
    "canvas": "#E9F1EB", "panel": "#FFFFFF", "line": "#D0DCD4", "grid": "#E8EEEA",
    "ink": "#17241D", "ink2": "#4B5C52", "ink3": "#5F6F65",
    "green": "#2E7D5B", "green_dark": "#1E4D3B", "green_soft": "#A5CFB9", "orange": "#C2561A", "gold": "#B07A10",
    "blue": "#3B76A8", "slate": "#9DAAA2", "plum": "#7A5195",
    "rail": "#163B2D", "rail_sel": "#2E7D5B", "rail_hover": "#225643", "rail_ink": "#FFFFFF", "rail_ink2": "#BCD6C8",
    "tile_ink2": "#DCEBE3",
}
FONT, FONT_SEMI, FONT_BOLD, FONT_NUM = "Segoe UI", "Segoe UI Semibold", "Segoe (Bold)", "Segoe UI Semibold"  # Power BI's own names

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
S_VISUAL = f"{SCHEMA}/item/report/definition/visualContainer/2.0.0/schema.json"
S_PAGE = f"{SCHEMA}/item/report/definition/page/1.4.0/schema.json"

# page grid: rail on the left, then headline, KPI tiles, panels, source line
M = 24
RAIL_W = 168
X0 = RAIL_W + M
CONTENT_W = PAGE_W - X0 - M
TILE_Y, TILE_H = 100, 96
PANEL_Y, PANEL_BOTTOM = 208, 680
GAP = 12


def tag(*parts: str) -> str:
    """Stable lineage tag, so rebuilding the project doesn't change every file."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "grocery-loyalty/" + "/".join(parts)))


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, obj) -> None:
    write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


# ---- data model (TMDL) ---------------------------------------------------------------------------
def q(name: str) -> str:
    """Quote a TMDL/DAX object name when it isn't a plain identifier."""
    return name if name.replace("_", "").isalnum() else "'" + name.replace("'", "''") + "'"


M_TYPES = {"date": "type date", "double": "type number", "int64": "Int64.Type", "string": "type text", "boolean": "type logical"}
TMDL_TYPES = {"date": "dateTime", "double": "double", "int64": "int64", "string": "string", "boolean": "boolean"}


class Col:
    def __init__(self, name, src=None, typ="string", fmt=None, hidden=False, sort_by=None, summarize="none", desc=None):
        self.name, self.src, self.typ, self.fmt = name, src or name, typ, fmt
        self.hidden, self.sort_by, self.summarize, self.desc = hidden, sort_by, summarize, desc


class Table:
    def __init__(self, name, cols, m_source=None, csv=None, extra_steps="", desc=None, hidden=False):
        self.name, self.cols, self.csv, self.desc, self.hidden = name, cols, csv, desc, hidden
        self.m_source, self.extra_steps = m_source, extra_steps
        self.measures: list[tuple[str, str, str | None, str, str | None]] = []

    def m(self) -> str:
        if self.m_source:
            return self.m_source
        keep = ", ".join(f'"{c.src}"' for c in self.cols if c.src in self.csv_cols)
        types = ", ".join(f'{{"{c.src}", {M_TYPES[c.typ]}}}' for c in self.cols if c.src in self.csv_cols)
        renames = ", ".join(f'{{"{c.src}", "{c.name}"}}' for c in self.cols if c.src in self.csv_cols and c.src != c.name)
        last = "Typed"
        lines = [
            "let",
            # DataFolder can be a web address (the GitHub copy) or a folder on this machine
            '    IsWeb = Text.StartsWith(DataFolder, "http"),',
            '    Folder = Text.TrimEnd(DataFolder, {"\\", "/"}) & (if IsWeb then "/" else "\\"),',
            f'    Raw = if IsWeb then Web.Contents(Folder & "{self.csv}") else File.Contents(Folder & "{self.csv}"),',
            '    Source = Csv.Document(Raw, [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
            "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
            f"    Kept = Table.SelectColumns(Promoted, {{{keep}}}),",
            "    Blanks = Table.ReplaceValue(Kept, \"\", null, Replacer.ReplaceValue, Table.ColumnNames(Kept)),",
            # en-US so "4.58" stays 4.58 on a Windows machine set to a comma-decimal locale
            f'    Typed = Table.TransformColumnTypes(Blanks, {{{types}}}, "en-US")',
        ]
        if renames:
            lines[-1] += ","
            lines.append(f"    Renamed = Table.RenameColumns(Typed, {{{renames}}})")
            last = "Renamed"
        if self.extra_steps:
            lines[-1] += ","
            lines += ["    " + s for s in self.extra_steps.strip().splitlines()]
            last = self.extra_steps.strip().splitlines()[-1].split("=")[0].strip()
        lines += ["in", f"    {last}"]
        return "\n".join(lines)

    def measure(self, name, expr, fmt=None, folder="", desc=None):
        self.measures.append((name, expr.strip("\n").rstrip(), fmt, folder, desc))

    def tmdl(self) -> str:
        out = []
        if self.desc:
            out.append(f"/// {self.desc}")
        out += [f"table {q(self.name)}", f"\tlineageTag: {tag(self.name)}", ""]
        for name, expr, fmt, folder, desc in self.measures:
            if desc:
                out.append(f"\t/// {desc}")
            body = [ln for ln in expr.splitlines()]
            if len(body) == 1:
                out.append(f"\tmeasure {q(name)} = {body[0].strip()}")
            else:
                out.append(f"\tmeasure {q(name)} =")
                base = min(len(ln) - len(ln.lstrip()) for ln in body if ln.strip())
                out += ["\t\t\t" + ln[base:] if ln.strip() else "" for ln in body]
            if fmt:
                out.append(f"\t\tformatString: {fmt}")
            if folder:
                out.append(f"\t\tdisplayFolder: {folder}")
            out += [f"\t\tlineageTag: {tag(self.name, 'measure', name)}", ""]
        for c in self.cols:
            if c.desc:
                out.append(f"\t/// {c.desc}")
            out += [f"\tcolumn {q(c.name)}", f"\t\tdataType: {TMDL_TYPES[c.typ]}"]
            if c.hidden or self.hidden:
                out.append("\t\tisHidden")
            if c.fmt:
                out.append(f"\t\tformatString: {c.fmt}")
            out += [f"\t\tlineageTag: {tag(self.name, 'col', c.name)}", f"\t\tsummarizeBy: {c.summarize}",
                    f"\t\tsourceColumn: {c.name}"]
            if c.sort_by:
                out.append(f"\t\tsortByColumn: {q(c.sort_by)}")
            out.append("")
            if c.typ == "date":
                out += ["\t\tannotation UnderlyingDateTimeDataType = Date", ""]
            out += ["\t\tannotation SummarizationSetBy = User", ""]
        out += [f"\tpartition {q(self.name)} = m", "\t\tmode: import", "\t\tsource ="]
        out += ["\t\t\t\t" + ln for ln in self.m().splitlines()]
        out += ["", "\tannotation PBI_ResultType = Table", ""]
        return "\n".join(out)


def small_table(name, cols, rows, desc):
    """A short lookup table typed in M, for slicer choices and scenario axes."""
    tdef = ", ".join(f"{q_m(c.name)} = {M_TYPES[c.typ].replace('type ', '')}" for c in cols)
    body = ", ".join("{" + ", ".join(json.dumps(v) for v in r) + "}" for r in rows)
    src = f"let\n    Source = #table(type table [{tdef}], {{{body}}})\nin\n    Source"
    return Table(name, cols, m_source=src, desc=desc)


def q_m(name):
    return name if name.replace("_", "").isalnum() else f'#"{name}"'


def check_names(tables: list[Table]) -> None:
    taken = {t.name.lower() for t in tables} | {c.name.lower() for t in tables for c in t.cols}
    clashes = [m[0] for t in tables for m in t.measures if m[0].lower() in taken]
    assert not clashes, f"measures that share a name with a table or column: {clashes}"


def write_model(tables: list[Table]) -> None:
    check_names(tables)
    if SM.exists():
        shutil.rmtree(SM)
    write_json(SM / "definition.pbism", {"$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                         "version": "4.0", "settings": {}})
    d = SM / "definition"
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1601\n\n")
    order = ["DataFolder"] + [t.name for t in tables]
    write(d / "model.tmdl", "\n".join([
        "model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tdiscourageImplicitMeasures", "\tsourceQueryCulture: en-US", "\tdataAccessOptions",
        "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
        "annotation __PBI_TimeIntelligenceEnabled = 0", "",
        f"annotation PBI_QueryOrder = {json.dumps(order)}", "",
    ] + [f"ref table {q(t.name)}" for t in tables]) + "\n\n")
    write(d / "expressions.tmdl", "\n".join([
        "/// Where the CSVs from src/export_powerbi.py live: the GitHub copy by default, or a local",
        "/// data/powerbi folder. Change it in Transform data > Edit parameters, then refresh.",
        f'expression DataFolder = "{DEFAULT_DATA_FOLDER}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]',
        f"\tlineageTag: {tag('DataFolder')}", "", "\tannotation PBI_ResultType = Text", "", ""]))
    for t in tables:
        if t.csv:
            t.csv_cols = set(csv_header(t.csv))
            missing = [c.src for c in t.cols if c.src not in t.csv_cols and not t.extra_steps]
            assert not missing, (t.name, missing)
        write(d / "tables" / f"{t.name}.tmdl", t.tmdl())


def csv_header(name: str) -> list[str]:
    return (HERE.parent / "data" / "powerbi" / name).read_text(encoding="utf-8").splitlines()[0].split(",")


# ---- report (PBIR JSON) --------------------------------------------------------------------------
def lit(v: str) -> dict:
    return {"expr": {"Literal": {"Value": v}}}


def text(s: str) -> dict:
    return lit("'" + s.replace("'", "''") + "'")


def num(n) -> dict:
    return lit(f"{n}D")


def integer(n: int) -> dict:
    """Integer-typed property. Power BI drops a visual's formatting if one is written as a decimal."""
    return lit(f"{n}L")


def boolean(b: bool) -> dict:
    return lit("true" if b else "false")


def colour(hex_: str) -> dict:
    return {"solid": {"color": text(hex_)}}


def measure_colour(name: str) -> dict:
    return {"solid": {"color": {"expr": {"Measure": {"Expression": {"SourceRef": {"Entity": "measures_calc"}}, "Property": name}}}}}


def mref(name):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": "measures_calc"}}, "Property": name}}


def cref(table, col):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


DISPLAY: dict[str, str] = {}  # measure name -> label on charts, filled in by build_pbip.py


def proj_m(name):
    p = {"field": mref(name), "queryRef": f"measures_calc.{name}", "nativeQueryRef": name}
    if name in DISPLAY:
        p["displayName"] = DISPLAY[name]
    return p


def proj_c(table, col):
    return {"field": cref(table, col), "queryRef": f"{table}.{col}", "nativeQueryRef": col, "active": True}


def props(**kw) -> list:
    return [{"properties": kw}]


def label_height(size_pt: float) -> int:
    """Smallest text box height (px) that shows one line of size_pt text without a scrollbar."""
    return math.ceil(size_pt * 4 / 3 * 1.45) + 20


def series(qref: str, **kw) -> dict:
    return {"properties": kw, "selector": {"metadata": qref}}


NO_CHROME = {"title": props(show=boolean(False)), "background": props(show=boolean(False)),
             "border": props(show=boolean(False)), "dropShadow": props(show=boolean(False))}


class Page:
    def __init__(self, name, display, bg_panels):
        self.name, self.display, self.bg_panels, self.visuals, self._z = name, display, bg_panels, [], 1000

    def add(self, vname, x, y, w, h, visual, filters=None):
        self._z += 100
        v = {"$schema": S_VISUAL, "name": vname,
             "position": {"x": x, "y": y, "z": self._z, "height": h, "width": w, "tabOrder": self._z}, "visual": visual}
        if filters:
            v["filterConfig"] = {"filters": filters}
        self.visuals.append(v)

    # ---- building blocks ---------------------------------------------------------------------
    def label(self, vname, x, y, w, h, runs, align="left"):
        """Static text. runs = [(text, size_pt, colour, font)] or (text, size_pt, colour, font, url) for a link."""
        def run(r):
            t, s, c, f = r[:4]
            out = {"value": t, "textStyle": {"fontFamily": f, "fontSize": f"{s}pt", "color": c}}
            if len(r) > 4:
                out["url"] = r[4]
            return out
        para = {"textRuns": [run(r) for r in runs]}
        if align != "left":
            para["horizontalTextAlignment"] = align
        # Power BI pads text boxes, so a box sized to the font clips the text and shows a scrollbar.
        # The text sits at the top, so a taller transparent box only adds room underneath.
        h = max(h, label_height(max(r[1] for r in runs)))
        y = min(y, PAGE_H - h)
        self.add(vname, x, y, w, h, {"visualType": "textbox", "objects": {"general": props(paragraphs=[para])},
                                     "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True})

    def card(self, vname, x, y, w, h, measure, size=26, colour_hex=C["ink"], font=FONT_NUM, full=False):
        labels = dict(color=colour(colour_hex), fontSize=num(size), fontFamily=text(font))
        if full:
            # The card's default "Auto" units turn $2,059.72 into $2.06K.
            labels.update(labelDisplayUnits=num(1))
        self.add(vname, x, y, w, h, {
            "visualType": "card",
            "query": {"queryState": {"Values": {"projections": [proj_m(measure)]}}},
            "objects": {"labels": props(**labels),
                        "categoryLabels": props(show=boolean(False))},
            "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True})

    def headline(self, vname, x, y, w, h, measure, size=18, colour_hex=C["ink"], font=FONT_BOLD):
        """Left-aligned text from a measure. A card centres its value, so this uses a multi-row card
        with the category label, accent bar and outline turned off. It draws a text value as its card
        title, so the style goes on cardTitle as well as dataLabels."""
        style = dict(color=colour(colour_hex), fontSize=num(size), fontFamily=text(font))
        self.add(vname, x, y, w, h, {
            "visualType": "multiRowCard",
            "query": {"queryState": {"Values": {"projections": [proj_m(measure)]}}},
            "objects": {"cardTitle": props(**style), "dataLabels": props(**style),
                        "categoryLabels": props(show=boolean(False)),
                        "card": props(outlineStyle=integer(0), barShow=boolean(False), cardPadding=num(0))},
            "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True})

    def kpi(self, prefix, x, y, w, title, value_measure, caption_measure):
        self.label(f"{prefix}_label", x + 8, y + 6, w - 16, 26, [(title, 10, C["tile_ink2"], FONT)], align="center")
        self.card(f"{prefix}_value", x + 8, y + 28, w - 16, 42, value_measure, 24, C["rail_ink"], full=True)
        self.card(f"{prefix}_caption", x + 8, y + 66, w - 16, 26, caption_measure, 10, C["tile_ink2"], FONT)

    def slicer(self, vname, x, y, w, h, table, col, default, header=None, item_size=10, dropdown=False):
        objects = {
            "data": props(mode=text("Dropdown" if dropdown else "HorizontalList")),
            "general": [{"properties": {
                "orientation": lit("1D"),
                "filter": {"filter": {"Version": 2, "From": [{"Name": "s", "Entity": table, "Type": 0}], "Where": [{"Condition": {"In": {
                    "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": col}}],
                    "Values": [[text(default)["expr"]]]}}}]}}}}],
            "selection": props(singleSelect=boolean(True), strictSingleSelect=boolean(True), selectAllCheckboxEnabled=boolean(False)),
            "items": props(fontColor=colour(C["ink"]), background=colour(C["panel"]), textSize=num(item_size), fontFamily=text(FONT)),
            "header": props(show=boolean(header is not None), **({"text": text(header), "fontColor": colour(C["ink2"]),
                                                                 "textSize": num(9), "fontFamily": text(FONT)} if header else {})),
        }
        self.add(vname, x, y, w, h, {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [proj_c(table, col)]}},
                      "sortDefinition": {"sort": [{"field": cref(table, col), "direction": "Ascending"}], "isDefaultSort": True}},
            "objects": objects, "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True})

    def line_chart(self, vname, x, y, w, h, category, measures, styles, filters=None, value_fmt=None, legend=True, x_scalar=True,
                   y_start=None):
        """measures: list of names; styles: {name: dict(colour, width, dash, marker)}."""
        data_points, line_styles = [], []
        for m in measures:
            st = styles[m]
            data_points.append(series(f"measures_calc.{m}", fill=colour(st["colour"])))
            ls = {"strokeWidth": num(st.get("width", 2)), "lineStyle": text(st.get("dash", "solid")),
                  "showMarker": boolean(st.get("marker", False))}
            if st.get("marker"):
                ls["markerSize"] = num(7)
                ls["markerShape"] = text("circle")
            line_styles.append(series(f"measures_calc.{m}", **ls))
        objects = {
            "dataPoint": data_points, "lineStyles": line_styles,
            "legend": props(show=boolean(legend), position=text("Top"), labelColor=colour(C["ink2"]), fontSize=num(9), showTitle=boolean(False)),
            "categoryAxis": props(axisType=text("Scalar" if x_scalar else "Categorical"), labelColor=colour(C["ink3"]), fontSize=num(9),
                                  showAxisTitle=boolean(False), gridlineShow=boolean(False)),
            "valueAxis": props(labelColor=colour(C["ink3"]), fontSize=num(9), showAxisTitle=boolean(False),
                               gridlineColor=colour(C["grid"]), gridlineStyle=text("solid")),
        }
        if value_fmt:
            objects["valueAxis"][0]["properties"]["labelDisplayUnits"] = num(1)
        if y_start is not None:
            objects["valueAxis"][0]["properties"]["start"] = num(y_start)
        self.add(vname, x, y, w, h, {
            "visualType": "lineChart",
            "query": {"queryState": {"Category": {"projections": [proj_c(*category)]},
                                     "Y": {"projections": [proj_m(m) for m in measures]}},
                      "sortDefinition": {"sort": [{"field": cref(*category), "direction": "Ascending"}], "isDefaultSort": True}},
            "objects": objects, "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True}, filters)

    def bar_chart(self, vname, x, y, w, h, category, measure, colour_measure=None, fixed_colour=None, horizontal=True):
        """Bars sorted from the largest value down."""
        fill = measure_colour(colour_measure) if colour_measure else colour(fixed_colour or C["slate"])
        selector = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]} if colour_measure else None
        dp = {"properties": {"fill": fill}}
        if selector:
            dp["selector"] = selector
        self.add(vname, x, y, w, h, {
            "visualType": "clusteredBarChart" if horizontal else "clusteredColumnChart",
            "query": {"queryState": {"Category": {"projections": [proj_c(*category)]}, "Y": {"projections": [proj_m(measure)]}},
                      "sortDefinition": {"sort": [{"field": mref(measure), "direction": "Descending"}]}},
            "objects": {
                "dataPoint": [dp],
                "labels": props(show=boolean(True), color=colour(C["ink"]), fontSize=num(10), fontFamily=text(FONT_SEMI)),
                "valueAxis": props(show=boolean(False), gridlineShow=boolean(False)),
                # maxMarginFactor: room for the category names (default 25%), so long names aren't cut
                "categoryAxis": props(labelColor=colour(C["ink2"]), fontSize=num(10), showAxisTitle=boolean(False),
                                      maxMarginFactor=num(45)),
                "legend": props(show=boolean(False)),
            },
            "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True})

    def donut(self, vname, x, y, w, h, measures=None, colours=None, category=None, measure=None, legend="Bottom", inner=62):
        """Either one slice per measure with its own colour, or one slice per category in theme colours."""
        state = ({"Y": {"projections": [proj_m(m) for m in measures]}} if measures else
                 {"Category": {"projections": [proj_c(*category)]}, "Y": {"projections": [proj_m(measure)]}})
        objects = {
            "labels": props(show=boolean(True), labelStyle=text("Percent of total"), color=colour(C["ink"]), fontSize=num(11),
                            fontFamily=text(FONT_SEMI)),
            "legend": props(show=boolean(True), position=text(legend), labelColor=colour(C["ink2"]), fontSize=num(10),
                            showTitle=boolean(False)),
            "slices": props(innerRadiusRatio=integer(inner)),
        }
        if measures:
            objects["dataPoint"] = [series(f"measures_calc.{m}", fill=colour(c)) for m, c in zip(measures, colours)]
        self.add(vname, x, y, w, h, {"visualType": "donutChart", "query": {"queryState": state}, "objects": objects,
                                     "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True})

    def column_pair(self, vname, x, y, w, h, category, measures, colours):
        self.add(vname, x, y, w, h, {
            "visualType": "clusteredColumnChart",
            "query": {"queryState": {"Category": {"projections": [proj_c(*category)]}, "Y": {"projections": [proj_m(m) for m in measures]}},
                      "sortDefinition": {"sort": [{"field": cref(*category), "direction": "Ascending"}], "isDefaultSort": True}},
            "objects": {
                "dataPoint": [series(f"measures_calc.{m}", fill=colour(c)) for m, c in zip(measures, colours)],
                # Auto units would turn 3,477 into 3.5K
                "labels": props(show=boolean(True), color=colour(C["ink"]), fontSize=num(9), labelDisplayUnits=num(1)),
                "legend": props(show=boolean(True), position=text("Top"), labelColor=colour(C["ink2"]), fontSize=num(9), showTitle=boolean(False)),
                "valueAxis": props(labelColor=colour(C["ink3"]), fontSize=num(9), showAxisTitle=boolean(False),
                                   gridlineColor=colour(C["grid"]), gridlineStyle=text("solid")),
                "categoryAxis": props(labelColor=colour(C["ink2"]), fontSize=num(9), showAxisTitle=boolean(False)),
            },
            "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True})

    def table(self, vname, x, y, w, h, fields, sort=None, size=10, row_padding=5):
        projections = [proj_c(*f) if isinstance(f, tuple) else proj_m(f) for f in fields]
        # In a table every field shares one role; Power BI shows only the "active" ones
        # when some are marked, so mark measures too or they disappear.
        for pr in projections:
            pr["active"] = True
        query = {"queryState": {"Values": {"projections": projections}}}
        if sort:
            query["sortDefinition"] = {"sort": [{"field": cref(*sort), "direction": "Ascending"}], "isDefaultSort": True}
        self.add(vname, x, y, w, h, {
            "visualType": "tableEx", "query": query,
            "objects": {
                "columnHeaders": props(fontColor=colour(C["ink2"]), backColor=colour(C["panel"]), fontFamily=text(FONT_SEMI),
                                       fontSize=num(size), outlineStyle=lit("0D")),
                "values": props(fontColorPrimary=colour(C["ink"]), backColorPrimary=colour(C["panel"]),
                                fontColorSecondary=colour(C["ink"]), backColorSecondary=colour(C["panel"]), fontSize=num(size),
                                fontFamily=text(FONT)),
                "grid": props(gridVertical=boolean(False), gridHorizontal=boolean(True), gridHorizontalColor=colour(C["line"]),
                              rowPadding=num(row_padding), outlineColor=colour(C["line"])),
                "total": props(totals=boolean(False)),
            },
            "visualContainerObjects": NO_CHROME, "drillFilterOtherVisuals": True})

    def json(self) -> dict:
        return {
            "$schema": S_PAGE, "name": self.name, "displayName": self.display, "displayOption": "FitToPage",
            "height": PAGE_H, "width": PAGE_W,
            "objects": {
                "background": props(image={"image": {
                    "name": text(f"{self.name}.png"),
                    "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources", "PackageType": 1, "ItemName": f"bg_{self.name}.png"}}},
                    "scaling": text("Fit")}}, transparency=num(0)),
                "outspace": props(color=colour(C["canvas"]), transparency=num(0)),
            },
        }


def nav_button(p: Page, target: str, label: str, y: float) -> None:
    """A button on the rail that opens another page. The current page's button is filled."""
    current = target == p.name
    fill, ink = (C["rail_sel"], C["rail_ink"]) if current else (C["rail"], C["rail_ink2"])
    # "show" goes in an entry without a selector (it applies to every state); colours and text go in
    # the default and hover states.
    state = lambda sid, **kw: {"properties": kw, "selector": {"id": sid}}
    every = lambda **kw: {"properties": kw}
    p.add(f"nav_{target}", 12, y, RAIL_W - 24, 36, {
        "visualType": "actionButton",
        "objects": {
            "fill": [every(show=boolean(True)),
                     state("default", fillColor=colour(fill), transparency=num(0)),
                     state("hover", fillColor=colour(C["rail_hover"] if not current else fill), transparency=num(0))],
            "text": [every(show=boolean(True)),
                     state("default", text=text(label), fontColor=colour(ink), fontSize=num(10),
                           fontFamily=text(FONT_SEMI if current else FONT), horizontalAlignment=text("left"), leftMargin=integer(12)),
                     state("hover", text=text(label), fontColor=colour(C["rail_ink"]))],
            "icon": [every(show=boolean(False))],
            "outline": [every(show=boolean(False))],
            "shape": props(tileShape=text("rectangleRounded"), roundEdge=integer(6)),
        },
        "visualContainerObjects": {**NO_CHROME, "visualLink": props(
            show=boolean(True), type=text("PageNavigation"), navigationSection=text(target))},
        "drillFilterOtherVisuals": True})


def rail(p: Page, pages) -> None:
    """Report name and one button per page. The rail itself is drawn into the background image."""
    p.label("rail_title", 14, 16, RAIL_W - 28, 76,
            [("Grocery loyalty\n", 13, C["rail_ink"], FONT_BOLD), ("Who to text", 10, C["rail_ink2"], FONT)])
    for i, (name, display) in enumerate(pages):
        nav_button(p, name, display, 96 + i * 44)


def header(p: Page, headline_measure: str | None = None, headline_text: str | None = None,
           subtitle_measure: str | None = None, subtitle_text: str | None = None) -> None:
    """Headline that states the finding, with a grey line of scope and units under it. A short
    rule above the headline is drawn into the background."""
    if headline_measure:
        p.headline("hdr_headline", X0 - 8, 26, CONTENT_W + 8, 46, headline_measure)
    else:
        p.label("hdr_headline", X0 - 4, 26, CONTENT_W + 4, 46, [(headline_text, 18, C["ink"], FONT_BOLD)])
    if subtitle_measure:
        p.headline("hdr_subtitle", X0 - 8, 66, CONTENT_W + 8, 30, subtitle_measure, size=10, colour_hex=C["ink2"], font=FONT)
    elif subtitle_text:
        p.label("hdr_subtitle", X0 - 4, 64, CONTENT_W + 4, 28, [(subtitle_text, 10, C["ink2"], FONT)])


def footer(p: Page, source: str) -> None:
    p.label("footer_left", X0 - 4, 684, CONTENT_W - 200, 20, [(source, 8, C["ink3"], FONT)])
    p.label("footer_right", PAGE_W - M - 200, 684, 200, 20, [("Neo Nguyen", 8, C["ink3"], FONT)], align="right")


def panel_title(p: Page, vname, x, y, w, title, note=None):
    p.label(f"{vname}_title", x + 10, y + 8, w * 0.6 if note else w - 20, 30, [(title, 12, C["ink"], FONT_SEMI)])
    if note:
        p.label(f"{vname}_note", x + w * 0.45, y + 10, w * 0.55 - 12, 26, [(note, 9, C["ink3"], FONT)], align="right")


def tiles(n, highlight=0, y=TILE_Y, h=TILE_H, kind="tile_hi"):
    """n filled KPI tiles, one highlighted: orange (tile_hi) or light green (tile_best). Returns the background boxes and each tile's (x, width)."""
    w = (CONTENT_W - GAP * (n - 1)) / n
    xs = [X0 + i * (w + GAP) for i in range(n)]
    return [(kind if i == highlight else "tile", x, y, w, h) for i, x in enumerate(xs)], xs, w


# ---- theme and background images -----------------------------------------------------------------
def theme() -> dict:
    ink, ink2, ink3 = C["ink"], C["ink2"], C["ink3"]
    solid = lambda h: {"solid": {"color": h}}
    return {
        "name": "Grocery Green",
        "dataColors": [C["green_dark"], C["green"], C["green_soft"], C["slate"], C["gold"], C["orange"], C["blue"], C["plum"]],
        "foreground": ink, "foregroundNeutralSecondary": ink2, "foregroundNeutralTertiary": ink3,
        "background": C["panel"], "backgroundLight": C["canvas"], "backgroundNeutral": C["line"],
        "tableAccent": C["green"], "good": C["green"], "neutral": C["gold"], "bad": C["orange"],
        "maximum": C["green"], "center": C["slate"], "minimum": C["panel"],
        "textClasses": {
            "callout": {"fontSize": 26, "fontFace": FONT_NUM, "color": ink},
            "title": {"fontSize": 12, "fontFace": FONT_SEMI, "color": ink},
            "header": {"fontSize": 12, "fontFace": FONT_SEMI, "color": ink},
            "label": {"fontSize": 10, "fontFace": FONT, "color": ink2},
        },
        "visualStyles": {
            "*": {"*": {
                "background": [{"show": False}],
                "border": [{"show": False}],
                "dropShadow": [{"show": False}],
                "title": [{"fontColor": solid(ink), "fontSize": 12, "fontFamily": FONT_SEMI}],
                "categoryAxis": [{"labelColor": solid(ink3), "gridlineShow": False, "showAxisTitle": False}],
                "valueAxis": [{"labelColor": solid(ink3), "gridlineColor": solid(C["grid"]), "showAxisTitle": False}],
                "legend": [{"labelColor": solid(ink2)}],
                "outspacePane": [{"backgroundColor": solid(C["panel"]), "foregroundColor": solid(ink), "transparency": 0,
                                  "borderColor": solid(C["line"])}],
                "filterCard": [{"$id": "Applied", "backgroundColor": solid(C["canvas"]), "foregroundColor": solid(ink), "transparency": 0},
                               {"$id": "Available", "backgroundColor": solid(C["panel"]), "foregroundColor": solid(ink), "transparency": 0}],
            }},
            "page": {"*": {"background": [{"color": solid(C["canvas"]), "transparency": 0}],
                           "outspace": [{"color": solid(C["canvas"]), "transparency": 0}]}},
            "card": {"*": {"labels": [{"color": solid(ink), "fontSize": 26, "fontFamily": FONT_NUM}],
                           "categoryLabels": [{"show": False}]}},
            "slicer": {"*": {"items": [{"fontColor": solid(ink), "background": solid(C["panel"])}],
                             "header": [{"fontColor": solid(ink2)}]}},
            "tableEx": {"*": {"columnHeaders": [{"fontColor": solid(ink2), "backColor": solid(C["panel"])}],
                              "values": [{"fontColorPrimary": solid(ink), "backColorPrimary": solid(C["panel"]),
                                          "fontColorSecondary": solid(ink), "backColorSecondary": solid(C["panel"])}],
                              "grid": [{"gridVertical": False, "gridHorizontalColor": solid(C["line"])}]}},
        },
    }


def draw_background(page: Page, path: Path) -> None:
    """2x PNG with the rail, the headline rule, panels and tiles. Visuals sit on top with transparent
    backgrounds."""
    s = 2
    fig = plt.figure(figsize=(PAGE_W * s / 100, PAGE_H * s / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, PAGE_W)
    ax.set_ylim(PAGE_H, 0)
    ax.axis("off")
    fig.patch.set_facecolor(C["canvas"])
    ax.add_patch(Rectangle((0, 0), RAIL_W, PAGE_H, color=C["rail"], lw=0))       # navigation rail
    ax.add_patch(Rectangle((X0, 18), 40, 4, color=C["orange"], lw=0))             # rule above the headline
    for kind, x, y, w, h in page.bg_panels:
        fill = {"panel": C["panel"], "tile": C["green_dark"], "tile_hi": C["orange"], "tile_best": C["green"]}[kind]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=10", facecolor=fill,
                                    edgecolor=C["line"] if kind == "panel" else fill, linewidth=1.0))
    fig.savefig(path, facecolor=C["canvas"])
    plt.close(fig)


def write_report(pages: list[Page]) -> None:
    for sub in ("definition", "StaticResources/RegisteredResources"):
        if (RP / sub).exists():
            shutil.rmtree(RP / sub)
    base = RP / "StaticResources/SharedResources/BaseThemes/CY24SU10.json"
    assert base.exists(), "the Power BI base theme file is missing"
    write_json(RP / "definition.pbir", {"$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json",
                                        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    d = RP / "definition"
    write_json(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    images = [{"name": f"bg_{p.name}.png", "path": f"bg_{p.name}.png", "type": "Image"} for p in pages]
    write_json(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/1.3.0/schema.json",
        "layoutOptimization": "None",
        "themeCollection": {
            "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.61", "type": "SharedResources"},
            "customTheme": {"name": "GroceryGreen.json", "reportVersionAtImport": "5.61", "type": "RegisteredResources"},
        },
        "objects": {"outspacePane": [{"properties": {"expanded": boolean(False), "visible": boolean(True)}}]},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": "CY24SU10", "path": "BaseThemes/CY24SU10.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "GroceryGreen.json", "path": "GroceryGreen.json", "type": "CustomTheme"}] + images},
        ],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True, "useEnhancedTooltips": True},
    })
    write_json(d / "pages" / "pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
                                            "pageOrder": [p.name for p in pages], "activePageName": pages[0].name})
    res = RP / "StaticResources" / "RegisteredResources"
    res.mkdir(parents=True, exist_ok=True)
    write_json(res / "GroceryGreen.json", theme())
    for p in pages:
        write_json(d / "pages" / p.name / "page.json", p.json())
        for v in p.visuals:
            write_json(d / "pages" / p.name / "visuals" / v["name"] / "visual.json", v)
        draw_background(p, res / f"bg_{p.name}.png")
