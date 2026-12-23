"""Build the Power BI report: tables, DAX measures and five pages. pbip.py does the file writing.

    .venv/bin/python powerbi/build_pbip.py

Open powerbi/GroceryLoyalty.pbip in Power BI Desktop afterwards.
"""
import pbip
from pbip import C, CONTENT_W, FONT, FONT_SEMI, GAP, NAME, PANEL_BOTTOM, PANEL_Y, SCHEMA, TILE_H, TILE_Y, X0
from pbip import Col, Page, Table, footer, header, panel_title, rail, small_table, tiles

PAGES = [("overview", "Overview"), ("customers", "Customers"), ("test", "SMS test"),
         ("who", "Who to text"), ("budget", "Budget")]
# one colour per send list, the same as in src/charts.py (a test checks)
LISTS = {"Expected profit": "#1A8A5A", "Predicted uplift": "#3C5CC8", "Longest since last visit": "#A8327F",
         "Random": C["slate"], "Biggest spenders": "#E0601F"}
SOURCE = "Source: X5 RetailHero, 400,162 loyalty members, 21 Nov 2018 to 18 Mar 2019."
ASSUMED = "Assumes a 25% margin, 2 per text, and the same lift whatever the offer. Currency is not named in the source."


def build_tables() -> list[Table]:
    t = [
        Table("Summary", [Col("Metric", "metric"), Col("Value", "value", "double")], csv="summary.csv", hidden=True,
              desc="One row per headline number."),
        Table("Segments", [
            Col("Segment", "segment", sort_by="Segment order"), Col("Segment order", "sort", "int64", hidden=True),
            Col("Segment members", "members", "int64", "#,0"), Col("Segment spend", "spend", "double", "#,0", hidden=True),
            Col("Visits", "visits", "double", "0.0"), Col("Days since visit", "days_since_visit", "double", "0.0"),
            Col("Lapsing share", "lapsing", "double", "0.0%"), Col("Control rate", "control_rate", "double", "0.0%"),
            Col("SMS rate", "sms_rate", "double", "0.0%"), Col("Segment lift value", "lift", "double", "+0.0;-0.0;0.0"),
            Col("Lift 95% CI", "ci")], csv="segments.csv", desc="RFM segments with their size, spend and SMS lift."),
        Table("Weekly", [Col("Week", "week_start", "date", "d mmm yyyy"), Col("Week shoppers", "shoppers", "int64", "#,0", hidden=True)],
              csv="weekly.csv", desc="Members shopping in each full week."),
        Table("Retention", [Col("Card issued", "cohort"), Col("Period", "period", "int64"),
                            Col("Retention value", "retention", "double", "0.0%", hidden=True)],
              csv="retention.csv", desc="Share of each card-issue cohort still shopping, by 28-day period."),
        Table("Balance", [Col("Before the SMS", "feature"), Col("Texted", "treated_mean", "double", "#,0.0"),
                          Col("Control", "control_mean", "double", "#,0.0"), Col("SMD", "smd", "double", "0.000")],
              csv="balance.csv", desc="Behaviour before the send, texted against control."),
        Table("Deciles", [Col("Decile", "uplift_decile", "int64"), Col("Decile predicted", "predicted", "double", hidden=True),
                          Col("Decile observed", "lift", "double", hidden=True)],
              csv="deciles.csv", desc="Decile 1 holds the clients with the highest predicted uplift."),
        Table("Groups", [Col("Group", "client_group"), Col("Group clients", "clients", "int64", "#,0"),
                         Col("Bought without SMS", "control_rate", "double", "0.0%"), Col("Bought with SMS", "sms_rate", "double", "0.0%"),
                         Col("Lift (pts)", "lift", "double", "+0.0;-0.0;0.0"), Col("95% CI", "ci")],
              csv="groups.csv", desc="Four groups from the predicted odds of buying with and without the SMS."),
        Table("Gain", [Col("Ranking", "ranking"), Col("Share texted (%)", "share_texted", "int64"),
                       Col("Extra buyers share", "share_of_extra_buyers", "double", "0%", hidden=True)],
              csv="gain.csv", desc="Share of all extra buyers reached by texting the top of each ranking."),
        Table("Profit Grid", [Col("Send list", "send_list"), Col("Members texted (%)", "budget_pct", "int64"),
                              Col("Offer bps", "offer_bps", "int64", hidden=True), Col("Grid profit", "profit", "double", "#,0", hidden=True)],
              csv="profit_grid.csv", desc="Profit of each send list at each budget and offer."),
        small_table("Budget Choice", [Col("Budget", sort_by="Budget pct"), Col("Budget pct", typ="int64", hidden=True)],
                    [[f"{b}%", b] for b in (10, 20, 30, 50, 70, 100)], "Share of members texted, picked on the budget page."),
        small_table("Offer Choice", [Col("Offer", sort_by="Offer size"), Col("Offer size", typ="int64", hidden=True)],
                    [["No offer", 0], ["1%", 100], ["2%", 200], ["3%", 300], ["5%", 500]], "What the offer costs, as a share of the basket."),
    ]
    m = Table("measures_calc", [Col("Placeholder", hidden=True)], desc="All report measures live here.",
              m_source="let\n    Source = #table(type table [Placeholder = text], {})\nin\n    Source")
    add_measures(m)
    return t + [m]


def k(v):
    """DAX: 338k, without the sign."""
    return f'FORMAT(ABS({v}) / 1000, "#,0") & "k"'


def add_measures(m: Table) -> None:
    def label(name, shown):
        pbip.DISPLAY[name] = shown

    def metric(name, key, fmt, folder):
        m.measure(name, f"""CALCULATE(MAX('Summary'[Value]), REMOVEFILTERS('Summary'), 'Summary'[Metric] = "{key}")""", fmt, folder)

    F = "Test"
    metric("Control Purchase Rate", "control_rate", "0.0%", F)
    metric("SMS Purchase Rate", "sms_rate", "0.0%", F)
    for name, key in [("SMS Lift", "lift"), ("SMS Lift Low", "lift_low"), ("SMS Lift High", "lift_high"),
                      ("CUPED Lift", "cuped_lift"), ("CUPED Low", "cuped_low"), ("CUPED High", "cuped_high")]:
        metric(name, key, "+0.0;-0.0;0.0", F)
    metric("Control Members", "control_members", "#,0", F)
    metric("SMS Members", "sms_members", "#,0", F)
    metric("Break-even Offer", "break_even_offer", "0.0%", F)
    m.measure("Would have bought anyway", "DIVIDE([Control Purchase Rate], [SMS Purchase Rate])", "0.0%", F,
              "Control purchase rate over the texted purchase rate: the share of texted buyers the SMS did not create.")
    m.measure("Bought because of the SMS", "1 - [Would have bought anyway]", "0.0%", F)
    m.measure("Texts per Extra Buyer", "DIVIDE(100, [SMS Lift])", "0", F)
    m.measure("Overview Headline", """
        FORMAT([Would have bought anyway], "0%") & " of texted members who bought would have bought anyway"
        """, None, F)
    m.measure("Test Headline", """
        "The SMS raised the purchase rate by " & FORMAT([SMS Lift], "0.0") & " points"
            & IF([SMS Lift Low] > 0, ", and the whole interval is above zero", ", but the interval includes zero")
        """, None, F)
    m.measure("Lift Value", 'FORMAT([SMS Lift], "+0.0;-0.0") & " pts"', None, F)
    m.measure("CUPED Value", 'FORMAT([CUPED Lift], "+0.0;-0.0") & " pts"', None, F)
    m.measure("Lift Caption", '"95% CI " & FORMAT([SMS Lift Low], "0.0") & " to " & FORMAT([SMS Lift High], "0.0")', None, F)
    m.measure("CUPED Caption", '"95% CI " & FORMAT([CUPED Low], "0.0") & " to " & FORMAT([CUPED High], "0.0")', None, F)
    m.measure("Control Caption", 'FORMAT([Control Members], "#,0") & " members held back"', None, F)
    m.measure("SMS Caption", 'FORMAT([SMS Members], "#,0") & " members texted"', None, F)
    m.measure("Extra Buyer Caption", '"texts for one extra buyer"', None, F)
    m.measure("Break-even Caption", '"of the basket, texting everyone"', None, F)

    F = "Members"
    metric("Members", "members", "#,0", F)
    metric("Receipts", "receipts", "#,0", F)
    metric("Top 20% Share", "top20_share", "0.0%", F)
    metric("Lapsing Members", "lapsing", "#,0", F)
    metric("Lapse Days", "lapse_days", "0", F)
    m.measure("Receipts Value", 'FORMAT([Receipts] / 1000000, "0.0") & "M"', None, F)
    m.measure("Members Caption", '"loyalty members"', None, F)
    metric("Days of Data", "days", "0", F)
    m.measure("Receipts Caption", '"receipts in " & FORMAT([Days of Data], "0") & " days"', None, F)
    m.measure("Top 20% Caption", '"of spend from the top 20%"', None, F)
    m.measure("Lapsing Caption", '"no visit for over " & FORMAT([Lapse Days], "0") & " days"', None, F)
    m.measure("Customers Headline", """
        "The top 20% of members bring " & FORMAT([Top 20% Share], "0%") & " of spend, and "
            & FORMAT(DIVIDE([Lapsing Members], [Members]), "0.0%") & " are drifting away"
        """, None, F)
    m.measure("Spend by Segment", "SUM('Segments'[Segment spend])", "#,0", F)
    m.measure("Spend Share", "DIVIDE([Spend by Segment], CALCULATE([Spend by Segment], REMOVEFILTERS('Segments')))", "0.0%", F)
    m.measure("Weekly Shoppers", "SUM('Weekly'[Week shoppers])", "#,0", F)
    for p in (1, 2, 3):
        m.measure(f"Days {p * 28 + 1} to {(p + 1) * 28}", f"CALCULATE(MAX('Retention'[Retention value]), 'Retention'[Period] = {p})", "0.0%", F)

    F = "Segments"
    for name, col, shown in [("Segment Lift", "Segment lift value", "Lift, points"), ("Segment Control Rate", "Control rate", "Held back"),
                             ("Segment SMS Rate", "SMS rate", "Texted")]:
        m.measure(name, f"MAX('Segments'[{col}])", "0.0" if "Lift" in name else "0%", F)
        label(name, shown)
    label(("Segments", "Segment members"), "Members")
    label(("Segments", "Segment lift value"), "Lift (pts)")
    label(("Segments", "Lift 95% CI"), "95% CI")
    label("Spend Share", "Spend share")
    m.measure("Segment Bar Colour", f"""IF(SELECTEDVALUE('Segments'[Segment]) = "Champions", "{C['orange']}", "{C['green']}")""", None, F,
              "Orange marks the best customers, who gain the least.")

    F = "Uplift"
    m.measure("Predicted Uplift by Decile", "SUM('Deciles'[Decile predicted])", "0.0", F)
    m.measure("Observed Lift by Decile", "SUM('Deciles'[Decile observed])", "0.0", F)
    label("Predicted Uplift by Decile", "Predicted")
    label("Observed Lift by Decile", "Observed")
    m.measure("Top Decile Lift", "CALCULATE(MAX('Deciles'[Decile observed]), REMOVEFILTERS('Deciles'), 'Deciles'[Decile] = 1)", "0.0", F)
    m.measure("Top Decile Value", 'FORMAT([Top Decile Lift], "+0.0;-0.0") & " pts"', None, F)
    m.measure("Top Decile Caption", '"lift in the top 10%"', None, F)
    for name in ("Predicted uplift", "Longest since last visit", "Biggest spenders", "Random"):
        m.measure(f"Gain, {name}", f"""CALCULATE(MAX('Gain'[Extra buyers share]), 'Gain'[Ranking] = "{name}")""", "0%", F)
        label(f"Gain, {name}", name)
        m.measure(f"Reached at 30%, {name}", f"""
            CALCULATE(MAX('Gain'[Extra buyers share]), REMOVEFILTERS('Gain'), 'Gain'[Ranking] = "{name}", 'Gain'[Share texted (%)] = 30)
            """, "0%", F, "Share of all extra buyers reached by texting 30% of members.")
    m.measure("Reached Caption", '"of extra buyers, texting 30%"', None, F)
    m.measure("Who Headline", """
        "The model's top 30% reaches " & FORMAT([Reached at 30%, Predicted uplift], "0%")
            & " of extra buyers; the top spenders reach " & FORMAT([Reached at 30%, Biggest spenders], "0%")
        """, None, F)

    F = "Budget"
    m.measure("Chosen Budget", "SELECTEDVALUE('Budget Choice'[Budget pct], 30)", "0", F)
    m.measure("Chosen Offer", "SELECTEDVALUE('Offer Choice'[Offer size], 0)", "0", F, "Offer in basis points of the basket.")
    m.measure("Profit at Choice", """
        VAR _b = [Chosen Budget]
        VAR _o = [Chosen Offer]
        RETURN CALCULATE(SUM('Profit Grid'[Grid profit]), 'Profit Grid'[Members texted (%)] = _b, 'Profit Grid'[Offer bps] = _o)
        """, "#,0", F, "Profit of the send list on the axis, at the budget and offer picked.")
    label("Profit at Choice", "Profit")
    colours = ", ".join(f'"{n}", "{c}"' for n, c in LISTS.items())
    m.measure("List Colour", f"SWITCH(SELECTEDVALUE('Profit Grid'[Send list]), {colours})", None, F)
    for name in LISTS:
        m.measure(f"Profit, {name}", f"""
            VAR _o = [Chosen Offer]
            RETURN CALCULATE(SUM('Profit Grid'[Grid profit]), 'Profit Grid'[Send list] = "{name}", 'Profit Grid'[Offer bps] = _o)
            """, "#,0", F, "Profit by budget at the offer picked.")
        label(f"Profit, {name}", name)
        m.measure(f"Chosen Profit, {name}", f"""
            VAR _b = [Chosen Budget]
            VAR _v = CALCULATE([Profit, {name}], REMOVEFILTERS('Profit Grid'), 'Profit Grid'[Members texted (%)] = _b)
            RETURN IF(_v < 0, "-", "") & {k('_v')}
            """, None, F)
    m.measure("Best List Value", """
        VAR _v = CALCULATE(SUM('Profit Grid'[Grid profit]), REMOVEFILTERS('Profit Grid'), 'Profit Grid'[Send list] = "Expected profit",
            'Profit Grid'[Members texted (%)] = 30, 'Profit Grid'[Offer bps] = 0)
        RETURN FORMAT(_v / 1000, "#,0") & "k"
        """, None, F)
    m.measure("Best List Caption", """
        VAR _v = CALCULATE(SUM('Profit Grid'[Grid profit]), REMOVEFILTERS('Profit Grid'), 'Profit Grid'[Send list] = "Biggest spenders",
            'Profit Grid'[Members texted (%)] = 30, 'Profit Grid'[Offer bps] = 0)
        RETURN "profit, against " & FORMAT(_v / 1000, "#,0") & "k for top spenders"
        """, None, F)
    m.measure("Budget Caption", """
        "texting " & FORMAT([Chosen Budget], "0") & "%, " & IF([Chosen Offer] = 0, "no offer", FORMAT([Chosen Offer] / 100, "0") & "% offer")
        """, None, F)
    m.measure("Budget Headline", f"""
        VAR _b = [Chosen Budget]
        VAR _best = CALCULATE([Profit, Expected profit], REMOVEFILTERS('Profit Grid'), 'Profit Grid'[Members texted (%)] = _b)
        VAR _spend = CALCULATE([Profit, Biggest spenders], REMOVEFILTERS('Profit Grid'), 'Profit Grid'[Members texted (%)] = _b)
        RETURN IF(_b = 100, "Texting everyone " & IF(_best < 0, "loses ", "makes ") & {k('_best')} & ", whichever list you start from",
            "The expected-profit list " & IF(_best < 0, "loses ", "makes ") & {k('_best')}
            & "; the biggest spenders " & IF(_spend < 0, "lose ", "make ") & {k('_spend')})
        """, None, F)


def build_pages() -> list[Page]:
    pages = []
    full = PANEL_BOTTOM - PANEL_Y

    def page(name, panels, headline, subtitle, source=SOURCE):
        p = Page(name, dict(PAGES)[name], [("panel", *b) for b in panels])
        rail(p, PAGES)
        header(p, headline, subtitle)
        footer(p, source)
        pages.append(p)
        return p

    def kpis(p, items, y=TILE_Y, highlight=0, kind="tile_hi"):
        boxes, xs, w = tiles(len(items), highlight, y, kind=kind)
        p.bg_panels += boxes
        for i, (x, (title, value, caption)) in enumerate(zip(xs, items)):
            p.kpi(f"kpi_{i + 1}", x, y, w, title, value, caption)

    # ---- 1. overview: the one number, who responds, what to do
    left, right_x = 430, X0 + 430 + GAP
    right, top, low_y = CONTENT_W - 430 - GAP, 318, PANEL_Y + 318 + GAP
    p = page("overview", [(X0, PANEL_Y, left, top), (right_x, PANEL_Y, right, top), (X0, low_y, CONTENT_W, PANEL_BOTTOM - low_y)],
             "Overview Headline", "An SMS promotion tested on 200,039 loyalty members of a grocery chain; half were held back at random")
    kpis(p, [("SMS lift", "Lift Value", "Lift Caption"), ("Cost of one extra buyer", "Texts per Extra Buyer", "Extra Buyer Caption"),
             ("Largest offer that pays", "Break-even Offer", "Break-even Caption"),
             ("Best list, 30% texted, no offer", "Best List Value", "Best List Caption")])
    panel_title(p, "buyers", X0, PANEL_Y, left, "Texted members who bought")
    p.donut("buyers_donut", X0 + 10, PANEL_Y + 38, left - 20, top - 46, measures=["Would have bought anyway", "Bought because of the SMS"],
            colours=[C["green_soft"], C["orange"]])
    panel_title(p, "lift", right_x, PANEL_Y, right, "SMS lift by customer segment", "Points added to the purchase rate")
    p.bar_chart("lift_bars", right_x + 8, PANEL_Y + 38, right - 16, top - 46, ("Segments", "Segment"), "Segment Lift", colour_measure="Segment Bar Colour")
    p.label("advice", X0 + 10, low_y + 8, CONTENT_W - 20, PANEL_BOTTOM - low_y - 12, [
        ("What I would do\n", 12, C["ink"], FONT_SEMI),
        ("1. With no offer, text everyone. An offer has to cost under 0.7% of the basket to pay for itself that way.\n", 10.5, C["ink2"], FONT),
        ("2. With a cap on texts, or a bigger offer, text the top of the expected-profit list and start with a small group.\n", 10.5, C["ink2"], FONT),
        ("3. Stop picking the biggest spenders: they respond least.\n", 10.5, C["ink2"], FONT),
        ("4. Hold back a random group in the next campaign, to check the model on fresh data.", 10.5, C["ink2"], FONT)])

    # ---- 2. customers: spend, segments, visits, retention
    left, right_x, right = 480, X0 + 480 + GAP, CONTENT_W - 480 - GAP  # wide enough for the donut's legend
    half_h, half_w = (full - GAP) / 2, (CONTENT_W - GAP) / 2
    low_y, right2 = PANEL_Y + half_h + GAP, X0 + half_w + GAP
    p = page("customers", [(X0, PANEL_Y, left, half_h), (right_x, PANEL_Y, right, half_h), (X0, low_y, half_w, half_h), (right2, low_y, half_w, half_h)],
             "Customers Headline", "RFM segments score each member on recency, frequency and spend over 118 days")
    kpis(p, [("Members", "Members", "Members Caption"), ("Receipts", "Receipts Value", "Receipts Caption"),
             ("Spend concentration", "Top 20% Share", "Top 20% Caption"), ("Lapsing", "Lapsing Members", "Lapsing Caption")], highlight=3)
    panel_title(p, "spend", X0, PANEL_Y, left, "Spend by segment")
    p.donut("spend_donut", X0 + 8, PANEL_Y + 36, left - 16, half_h - 42, category=("Segments", "Segment"), measure="Spend by Segment", legend="Right")
    panel_title(p, "segments", right_x, PANEL_Y, right, "Segments")
    p.table("segments_table", right_x + 10, PANEL_Y + 38, right - 20, half_h - 44,
            [("Segments", "Segment"), ("Segments", "Segment members"), "Spend Share", ("Segments", "Visits"), ("Segments", "Days since visit"),
             ("Segments", "Lapsing share")], sort=("Segments", "Segment"), size=10, row_padding=2)
    panel_title(p, "weekly", X0, low_y, half_w, "Members shopping each week", "The dip is New Year")
    p.line_chart("weekly_chart", X0 + 8, low_y + 36, half_w - 16, half_h - 42, ("Weekly", "Week"), ["Weekly Shoppers"],
                 {"Weekly Shoppers": {"colour": C["green"], "width": 3}}, legend=False, y_start=0, units=1000)
    panel_title(p, "retention", right2, low_y, half_w, "Still shopping, by card issue date", "Of members active in days 1 to 28")
    p.table("retention_table", right2 + 10, low_y + 34, half_w - 20, half_h - 64,
            [("Retention", "Card issued"), "Days 29 to 56", "Days 57 to 84", "Days 85 to 112"], sort=("Retention", "Card issued"), size=9, row_padding=0)
    p.label("retention_why", right2 + 10, low_y + half_h - 32, half_w - 20, 30,
            [("Days 85 to 112 look high, probably because the data keeps members active near the SMS.", 9, C["orange"], FONT)])

    # ---- 3. the SMS test
    p = page("test", [(X0, PANEL_Y, half_w, full), (right2, PANEL_Y, half_w, half_h), (right2, low_y, half_w, half_h)],
             "Test Headline", "Randomised 50/50 split of 200,039 members. Sample ratio check: p = 0.86")
    kpis(p, [("Bought, texted", "SMS Purchase Rate", "SMS Caption"), ("Bought, held back", "Control Purchase Rate", "Control Caption"),
             ("Lift", "Lift Value", "Lift Caption"), ("Lift, adjusted for past visits", "CUPED Value", "CUPED Caption")], highlight=2)
    panel_title(p, "rates", X0, PANEL_Y, half_w, "Purchase rate by segment")
    p.column_pair("rates_chart", X0 + 8, PANEL_Y + 38, half_w - 16, full - 46, ("Segments", "Segment"),
                  ["Segment Control Rate", "Segment SMS Rate"], [C["green_soft"], C["green_dark"]])
    panel_title(p, "ci", right2, PANEL_Y, half_w, "Lift by segment", "Percentage points")
    p.table("ci_table", right2 + 10, PANEL_Y + 38, half_w - 20, half_h - 44,
            [("Segments", "Segment"), ("Segments", "Control rate"), ("Segments", "SMS rate"), ("Segments", "Segment lift value"), ("Segments", "Lift 95% CI")],
            sort=("Segments", "Segment"), size=10, row_padding=2)
    panel_title(p, "balance", right2, low_y, half_w, "Same members before the SMS?", "SMD under 0.1 counts as balanced")
    p.table("balance_table", right2 + 10, low_y + 38, half_w - 20, half_h - 44,
            [("Balance", c) for c in ("Before the SMS", "Texted", "Control", "SMD")], size=10, row_padding=2)

    # ---- 4. who to text
    top, low_y2 = 290, PANEL_Y + 290 + GAP
    p = page("who", [(X0, PANEL_Y, half_w, top), (right2, PANEL_Y, half_w, top), (X0, low_y2, CONTENT_W, PANEL_BOTTOM - low_y2)],
             "Who Headline", "Two gradient-boosted models predict buying with and without the SMS. Every member is scored by models that never saw them")
    kpis(p, [("Predicted uplift, top 10%", "Top Decile Value", "Top Decile Caption"),
             ("Predicted uplift", "Reached at 30%, Predicted uplift", "Reached Caption"),
             ("Longest since last visit", "Reached at 30%, Longest since last visit", "Reached Caption"),
             ("Biggest spenders", "Reached at 30%, Biggest spenders", "Reached Caption")], highlight=1, kind="tile_best")
    panel_title(p, "deciles", X0, PANEL_Y, half_w, "Lift by predicted-uplift decile", "Points; 1 = highest predicted")
    p.column_pair("deciles_chart", X0 + 8, PANEL_Y + 36, half_w - 16, top - 42, ("Deciles", "Decile"),
                  ["Predicted Uplift by Decile", "Observed Lift by Decile"], [C["green_soft"], C["green_dark"]])
    panel_title(p, "gain", right2, PANEL_Y, half_w, "Share of extra buyers reached", "By % of members texted")
    p.line_chart("gain_chart", right2 + 8, PANEL_Y + 36, half_w - 16, top - 42, ("Gain", "Share texted (%)"),
                 [f"Gain, {n}" for n in ("Predicted uplift", "Longest since last visit", "Random", "Biggest spenders")],
                 {f"Gain, {n}": {"colour": c, "width": 3 if n == "Predicted uplift" else 2, "dash": "dashed" if n == "Random" else "solid"}
                  for n, c in LISTS.items()}, y_start=0)
    panel_title(p, "groups", X0, low_y2, CONTENT_W, "The four textbook groups", "Only 676 members look put off, and their interval includes zero")
    p.table("groups_table", X0 + 10, low_y2 + 36, CONTENT_W - 20, PANEL_BOTTOM - low_y2 - 40,
            [("Groups", c) for c in ("Group", "Group clients", "Bought without SMS", "Bought with SMS", "Lift (pts)", "95% CI")],
            sort=("Groups", "Group clients"), descending=True, size=10, row_padding=1)

    # ---- 5. budget simulator
    strip, kpi_y = 60, TILE_Y + 60 + GAP
    main_y = kpi_y + TILE_H + GAP
    p = page("budget", [(X0, TILE_Y, CONTENT_W, strip), (X0, main_y, half_w, PANEL_BOTTOM - main_y), (right2, main_y, half_w, PANEL_BOTTOM - main_y)],
             "Budget Headline", "Pick how many members to text and what the offer costs", ASSUMED)
    p.label("budget_label", X0 + 10, TILE_Y + 14, 100, 30, [("Text this share", 10, C["ink2"], FONT)])
    p.slicer("budget_slicer", X0 + 112, TILE_Y + 8, 440, 44, "Budget Choice", "Budget", "30%")
    p.label("offer_label", X0 + 570, TILE_Y + 14, 80, 30, [("Offer cost", 10, C["ink2"], FONT)])
    p.slicer("offer_slicer", X0 + 650, TILE_Y + 8, 400, 44, "Offer Choice", "Offer", "No offer")
    kpis(p, [(n, f"Chosen Profit, {n}", "Budget Caption") for n in ("Expected profit", "Longest since last visit", "Random", "Biggest spenders")], y=kpi_y, kind="tile_best")
    panel_title(p, "lists", X0, main_y, half_w, "Profit by send list", "At the choice above")
    p.bar_chart("lists_bars", X0 + 8, main_y + 38, half_w - 16, PANEL_BOTTOM - main_y - 46, ("Profit Grid", "Send list"), "Profit at Choice",
                colour_measure="List Colour", units=1000)
    panel_title(p, "curve", right2, main_y, half_w, "Profit by share of members texted", "At the chosen offer")
    p.line_chart("curve_chart", right2 + 8, main_y + 38, half_w - 16, PANEL_BOTTOM - main_y - 46, ("Profit Grid", "Members texted (%)"),
                 [f"Profit, {n}" for n in LISTS], {f"Profit, {n}": {"colour": c, "width": 3 if n == "Expected profit" else 2,
                                                                  "dash": "dashed" if n == "Random" else "solid"} for n, c in LISTS.items()},
                 units=1000, legend_size=8)
    return pages


def main() -> None:
    tables, pages = build_tables(), build_pages()
    pbip.write_model(tables)
    pbip.write_report(pages)
    pbip.write_json(pbip.HERE / f"{NAME}.pbip", {"$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                                 "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})
    print(f"wrote {len(tables)} tables, {sum(len(t.measures) for t in tables)} measures, {len(pages)} pages")


if __name__ == "__main__":
    main()
