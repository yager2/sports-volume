"""Build state_gaming_tracker.xlsx from data/all_states_long.csv.

Sheets
  Read Me            how to read the workbook, metric definitions
  Latest Month       one row per state: latest month's handle, GGR, hold, promo,
                     promo % of GGR, NGR, tax, YoY - OSB block then iGaming block
  OSB Handle / OSB GGR / OSB Promo / OSB NGR / OSB Hold %
  iGaming GGR / iGaming NGR / iGaming Promo / iGaming Handle / iGaming Hold %
                     month x state grids (+ line chart of the largest states)
  <ST>               one sheet per state: every product & metric by month
  Operators          operator / licensee level detail (filterable)
  Data               every statewide number with the regulator's label + source URL
  Sources            every state, its regulator, link, cadence and automation status
"""

import csv
import os
from collections import defaultdict
from datetime import datetime, timezone

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from tracker.common import DATA_DIR, ROOT
from tracker.operators import classify
from tracker.sources import as_dicts
from tracker.weekly import basis
import build_companies

OUT = os.path.join(ROOT, "state_gaming_tracker.xlsx")
FONT = "Arial"
F = Font(name=FONT, size=10)
FB = Font(name=FONT, size=10, bold=True)
FH = Font(name=FONT, size=10, bold=True, color="FFFFFF")
FT = Font(name=FONT, size=14, bold=True)
FI = Font(name=FONT, size=10, italic=True, color="7F7F7F")
FL = Font(name=FONT, size=10, color="0563C1", underline="single")
HDR = PatternFill("solid", fgColor="1F3864")
BAND = PatternFill("solid", fgColor="F2F2F2")
FALLBACK = PatternFill("solid", fgColor="FFF2CC")
MONEY = '$#,##0;($#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
THIN = Border(bottom=Side(style="thin", color="BFBFBF"))

METRIC_NAMES = {"handle": "Handle", "ggr": "GGR", "promo": "Promo", "ngr": "NGR / Taxable", "tax": "Tax"}
PRODUCT_NAMES = {"osb": "Online sports", "retail_sb": "Retail sports", "sb_total": "Sports (online+retail)",
                 "igaming": "iGaming total", "igaming_slots": "iGaming slots",
                 "igaming_tables": "iGaming tables", "igaming_poker": "iGaming poker"}


def load():
    with open(os.path.join(DATA_DIR, "all_states_long.csv"), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["value"] = float(r["value"])
        r["label"] = r["label"].lstrip("=+-@ ")  # never let text be read as a formula
    return rows


def header(ws, row, values, widths=None):
    for c, v in enumerate(values, 1):
        cell = ws.cell(row=row, column=c, value=v)
        cell.font, cell.fill = FH, HDR
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    if widths:
        for c, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(c)].width = w


def style_line_chart(ch, title, ytitle):
    ch.title = title
    ch.y_axis.title = ytitle
    ch.x_axis.title = "Month"
    ch.height, ch.width = 9, 22
    ch.roundedCorners = False
    ch.legend.overlay = False
    ch.legend.position = "r"
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.x_axis.number_format = "@"
    ch.x_axis.tickLblSkip = 3


def build(path=OUT):
    rows = load()
    tot = [r for r in rows if r["operator"] == "TOTAL"]
    ops = [r for r in rows if r["operator"] != "TOTAL"]
    T = {(r["state"], r["period"], r["product"], r["metric"]): r for r in tot}
    months = sorted({r["period"] for r in tot})
    src = {s["state"]: s for s in as_dicts()}

    wb = Workbook()
    readme = wb.active
    readme.title = "Read Me"

    # ------------------------------------------------------------ grids
    def value(st, p, group, metric):
        """(value, fell_back_to_combined) for the OSB / iGaming grids.
        OSB: handle and GGR always come from the same basis so hold is
        consistent - online if the state gives both online, else the
        combined online+retail figures. Other metrics prefer online."""
        if group != "osb":
            r = T.get((st, p, "igaming", metric))
            return (r["value"], False) if r else (None, False)
        has = lambda prod: all((st, p, prod, m) in T for m in ("handle", "ggr"))
        if metric in ("handle", "ggr") and not has("osb") and has("sb_total"):
            order = ("sb_total", "osb")
        else:
            order = ("osb", "sb_total")
        for prod in order:
            r = T.get((st, p, prod, metric))
            if r:
                return r["value"], prod == "sb_total"
        return None, False

    grid_states = {}
    for group in ("osb", "igaming"):
        prods = ("osb", "sb_total") if group == "osb" else ("igaming",)
        grid_states[group] = sorted({r["state"] for r in tot if r["product"] in prods})

    grid_sheets = {}
    for group, label, metrics in [("osb", "OSB", ["handle", "ggr", "promo", "ngr"]),
                                  ("igaming", "iGaming", ["ggr", "ngr", "promo", "handle"])]:
        states = grid_states[group]
        for metric in metrics:
            name = f"{label} {METRIC_NAMES[metric].split(' /')[0]}"
            ws = wb.create_sheet(name)
            grid_sheets[(group, metric)] = ws
            ws["A1"] = f"{label} - {METRIC_NAMES[metric]} by state, monthly (US$)"
            ws["A1"].font = FT
            ws["A2"] = ("Blank = state does not publish this metric (or month not yet released). "
                        "Yellow cell = state reports online + retail combined only.")
            ws["A2"].font = FI
            header(ws, 4, ["Month"] + states + ["Total (states reporting)"], [10] + [13] * len(states) + [16])
            for i, p in enumerate(months):
                r = 5 + i
                ws.cell(row=r, column=1, value=p).font = F
                for j, st in enumerate(states):
                    v, fb = value(st, p, group, metric)
                    if v is None:
                        continue
                    c = ws.cell(row=r, column=2 + j, value=v)
                    c.font, c.number_format = F, MONEY
                    if fb:
                        c.fill = FALLBACK
                tc = ws.cell(row=r, column=2 + len(states),
                             value=f"=SUM({get_column_letter(2)}{r}:{get_column_letter(1 + len(states))}{r})")
                tc.font, tc.number_format = FB, MONEY
            ws.freeze_panes = "B5"
            # chart: the 6 states with the largest latest-12-month total
            last = months[-12:]
            size = {st: sum((value(st, p, group, metric)[0] or 0) for p in last) for st in states}
            top = [st for st in sorted(states, key=lambda s: -size[s]) if size[st] > 0][:6]
            if top and len(months) > 2:
                ch = LineChart()
                style_line_chart(ch, f"{label} {METRIC_NAMES[metric]} - largest states", "US$")
                for st in top:
                    col = 2 + states.index(st)
                    ch.add_data(Reference(ws, min_col=col, min_row=4, max_row=4 + len(months)), titles_from_data=True)
                ch.set_categories(Reference(ws, min_col=1, min_row=5, max_row=4 + len(months)))
                ch.y_axis.number_format = '$#,##0,,"M"'
                ws.add_chart(ch, f"{get_column_letter(len(states) + 4)}4")

        # hold % grid: formulas over the GGR and Handle grids (same layout)
        name = f"{label} Hold %"
        ws = wb.create_sheet(name)
        ws["A1"] = f"{label} - Hold % (GGR / Handle), formula-driven from the '{label} GGR' and '{label} Handle' sheets"
        ws["A1"].font = FT
        ws["A2"] = ("iGaming hold uses wagers as handle - slots recycle winnings, so iGaming hold (~3%) is "
                    "not comparable to sports hold (~9%).") if group == "igaming" else \
                   "Hold is computed only where a state publishes both GGR and handle."
        ws["A2"].font = FI
        header(ws, 4, ["Month"] + states + ["All reporting"], [10] + [10] * len(states) + [13])
        g, h = f"'{label} GGR'", f"'{label} Handle'"
        for i, p in enumerate(months):
            r = 5 + i
            ws.cell(row=r, column=1, value=p).font = F
            for j in range(len(states) + 1):
                cl = get_column_letter(2 + j)
                c = ws.cell(row=r, column=2 + j,
                            value=f'=IF(OR({g}!{cl}{r}="",{h}!{cl}{r}="",N({h}!{cl}{r})=0),"",{g}!{cl}{r}/{h}!{cl}{r})')
                c.font, c.number_format = F, PCT
        ws.freeze_panes = "B5"

    # ------------------------------------------------------------ latest month
    lm = wb.create_sheet("Latest Month", 1)
    lm["A1"] = "Latest reported month by state"
    lm["A1"].font = FT
    lm["A2"] = (f"Built {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}. Hold %, Promo % and YoY are Excel formulas. "
                "'Prior-yr GGR' is the same month one year earlier.")
    lm["A2"].font = FI
    cols = ["State", "Product", "Latest month", "Handle", "GGR", "Hold %", "Promo", "Promo % of GGR",
            "NGR / Taxable", "Tax", "Prior-yr GGR", "YoY GGR %", "Regulator"]
    r = 4
    for group, title in [("osb", "ONLINE SPORTS BETTING"), ("igaming", "iGAMING (ONLINE CASINO)")]:
        lm.cell(row=r, column=1, value=title).font = FB
        r += 1
        header(lm, r, cols, [7, 20, 11, 16, 15, 8, 14, 10, 15, 13, 15, 9, 38])
        r += 1
        for st in grid_states[group]:
            have = [p for p in months if any(value(st, p, group, m)[0] is not None for m in ("ggr", "handle", "ngr"))]
            if not have:
                continue
            p = have[-1]
            vals = {m: value(st, p, group, m) for m in ("handle", "ggr", "promo", "ngr", "tax")}
            combined = any(fb for _, fb in vals.values())
            py = f"{int(p[:4]) - 1}{p[4:]}"
            pyg = value(st, py, group, "ggr")[0]
            lm.cell(row=r, column=1, value=st).font = FB
            which = [METRIC_NAMES[m].split(" /")[0] for m, (v, fb) in vals.items() if fb]
            online = [m for m, (v, fb) in vals.items() if v is not None and not fb]
            if not combined:
                prod_label = PRODUCT_NAMES[group]
            elif not online:
                prod_label = "Sports, online + retail combined"
            else:
                prod_label = f"Online; online+retail for: {', '.join(which)}"
            lm.cell(row=r, column=2, value=prod_label).font = F
            lm.cell(row=r, column=3, value=p).font = F
            for col, m in [(4, "handle"), (5, "ggr"), (7, "promo"), (9, "ngr"), (10, "tax")]:
                v = vals[m][0]
                c = lm.cell(row=r, column=col, value=v)
                c.font, c.number_format = F, MONEY
            c = lm.cell(row=r, column=11, value=pyg)
            c.font, c.number_format = F, MONEY
            for col, f in [(6, f'=IF(OR(D{r}="",E{r}="",N(D{r})=0),"",E{r}/D{r})'),
                           (8, f'=IF(OR(G{r}="",E{r}="",N(E{r})=0),"",G{r}/E{r})'),
                           (12, f'=IF(OR(K{r}="",E{r}="",N(K{r})=0),"",E{r}/K{r}-1)')]:
                c = lm.cell(row=r, column=col, value=f)
                c.font, c.number_format = F, PCT
            lm.cell(row=r, column=13, value=src.get(st, {}).get("regulator", "")).font = F
            if st in ("MI",) and vals["promo"][0] is not None:
                lm.cell(row=r, column=7).comment = Comment("Derived: gross receipts - adjusted gross receipts", "tracker")
            for col in range(1, 14):
                lm.cell(row=r, column=col).border = THIN
            r += 1
        r += 2
    lm.freeze_panes = "A4"

    # ------------------------------------------------------------ state sheets
    for st in sorted({r["state"] for r in tot}):
        ws = wb.create_sheet(st)
        s = src.get(st, {})
        ws["A1"] = f"{st} - {s.get('regulator', '')}"
        ws["A1"].font = FT
        ws["A2"] = s.get("url", "")
        ws["A2"].font = FL
        ws["A3"] = s.get("notes", "")
        ws["A3"].font = FI
        prods = [p for p in PRODUCT_NAMES if any(r["product"] == p for r in tot if r["state"] == st)]
        col = 2
        layout = []  # (col, product, metric or 'hold')
        for p in prods:
            mets = [m for m in METRIC_NAMES if any(r["product"] == p and r["metric"] == m for r in tot if r["state"] == st)]
            if "handle" in mets and "ggr" in mets:
                mets.insert(mets.index("ggr") + 1, "hold")
            ws.cell(row=5, column=col, value=PRODUCT_NAMES[p]).font = FB
            for m in mets:
                layout.append((col, p, m))
                col += 1
        bcol = len(layout) + 2
        header(ws, 6, ["Month"] + [("Hold %" if m == "hold" else METRIC_NAMES[m]) for _, _, m in layout],
               [10] + [14] * len(layout))
        st_months = sorted({r["period"] for r in tot if r["state"] == st})
        # "How this month was built": weekly-built months (WV's newest, MT) say how many
        # days of weekly reports they cover; estimates are shaded.
        notes = {}
        for r in tot:
            if r["state"] != st:
                continue
            b = basis(r["label"])
            if r["label"].startswith("SECONDARY:"):
                b = "Secondary source: Covers.com (online only from Sep 2025; online + retail before)"
            if r["label"].startswith("ESTIMATE:") and not b:
                b = "Estimate: " + r["label"].split(":", 1)[1].strip().split(".")[0]
            if b:
                notes.setdefault(r["period"], set()).add(b)
        if notes:
            ws.cell(row=6, column=bcol, value="How this month was built").font = FB
            ws.cell(row=6, column=bcol).fill = PatternFill("solid", fgColor="E8EEF5")
            ws.column_dimensions[get_column_letter(bcol)].width = 60
        for i, pm in enumerate(st_months):
            rr = 7 + i
            ws.cell(row=rr, column=1, value=pm).font = F
            for c, p, m in layout:
                if m == "hold":
                    h = get_column_letter(next(cc for cc, pp, mm in layout if pp == p and mm == "handle"))
                    g = get_column_letter(next(cc for cc, pp, mm in layout if pp == p and mm == "ggr"))
                    cell = ws.cell(row=rr, column=c, value=f'=IF(OR({h}{rr}="",{g}{rr}="",N({h}{rr})=0),"",{g}{rr}/{h}{rr})')
                    cell.number_format = PCT
                else:
                    v = T.get((st, pm, p, m))
                    if not v:
                        continue
                    cell = ws.cell(row=rr, column=c, value=v["value"])
                    cell.number_format = MONEY
                cell.font = F
            if notes:
                txt = "; ".join(sorted(notes.get(pm, []))) or "Regulator's monthly report"
                bc = ws.cell(row=rr, column=bcol, value=txt)
                bc.font = F
                tint = "FFF4C2" if ("scaled up" in txt or txt.startswith("Estimate")) else \
                    "FBE3D6" if txt.startswith("Secondary") else None
                if tint:
                    for c in [1] + [c for c, _, _ in layout] + [bcol]:
                        ws.cell(row=rr, column=c).fill = PatternFill("solid", fgColor=tint)
        # label row: what each column is called by the regulator (latest month)
        for c, p, m in layout:
            if m == "hold":
                continue
            lab = next((r["label"] for r in reversed(tot) if r["state"] == st and r["product"] == p and r["metric"] == m), "")
            ws.cell(row=6, column=c).comment = Comment(f"Regulator's label: {lab}", "tracker")
        ws.freeze_panes = "B7"
        # chart: GGR (or handle) per product
        series = [(c, p) for c, p, m in layout if m == "ggr"] or [(c, p) for c, p, m in layout if m == "handle"]
        if series and len(st_months) > 2:
            ch = LineChart()
            what = "GGR" if any(m == "ggr" for _, _, m in layout) else "Handle"
            style_line_chart(ch, f"{st} {what} by product", "US$")
            for c, p in series:
                ch.add_data(Reference(ws, min_col=c, min_row=6, max_row=6 + len(st_months)), titles_from_data=False)
                ch.series[-1].tx = None
            from openpyxl.chart.series import SeriesLabel
            for sser, (c, p) in zip(ch.series, series):
                sser.tx = SeriesLabel(v=PRODUCT_NAMES[p])
            ch.set_categories(Reference(ws, min_col=1, min_row=7, max_row=6 + len(st_months)))
            ch.y_axis.number_format = '$#,##0,,"M"'
            ws.add_chart(ch, f"{get_column_letter(len(layout) + (4 if notes else 3))}6")

    # ------------------------------------------------------------ operators
    wo = wb.create_sheet("Operators")
    header(wo, 1, ["State", "Month", "Product", "Operator / licensee (as reported)", "Brand", "Parent company",
                   "Metric", "Value", "Regulator's label"],
           [7, 10, 20, 42, 30, 30, 14, 16, 50])
    for i, r in enumerate(sorted(ops, key=lambda r: (r["state"], r["period"], r["product"], r["operator"], r["metric"])), 2):
        brand, parent, _ = classify(r["state"], r["operator"], r["product"])
        for c, v in enumerate([r["state"], r["period"], PRODUCT_NAMES[r["product"]], r["operator"], brand, parent,
                               METRIC_NAMES[r["metric"]], r["value"], r["label"]], 1):
            cell = wo.cell(row=i, column=c, value=v)
            cell.font = F
        wo.cell(row=i, column=8).number_format = MONEY
    wo.auto_filter.ref = f"A1:I{len(ops) + 1}"
    wo.freeze_panes = "A2"

    # ------------------------------------------------------------ data
    wd = wb.create_sheet("Data")
    header(wd, 1, ["State", "Month", "Product", "Metric", "Value", "Regulator's label", "Source"],
           [7, 10, 20, 14, 16, 55, 70])
    for i, r in enumerate(sorted(tot, key=lambda r: (r["state"], r["period"], r["product"], r["metric"])), 2):
        for c, v in enumerate([r["state"], r["period"], PRODUCT_NAMES[r["product"]], METRIC_NAMES[r["metric"]],
                               r["value"], r["label"], r["source_url"]], 1):
            wd.cell(row=i, column=c, value=v).font = F
        wd.cell(row=i, column=5).number_format = MONEY
    wd.auto_filter.ref = f"A1:G{len(tot) + 1}"
    wd.freeze_panes = "A2"

    # ------------------------------------------------------------ sources
    wsrc = wb.create_sheet("Sources")
    header(wsrc, 1, ["State", "Status", "Months in workbook", "Regulator", "Products", "Source link",
                     "Cadence / format", "Metrics published", "Notes"],
           [7, 11, 18, 34, 26, 60, 30, 45, 55])
    order = {"automated": 0, "delayed": 1, "secondary": 2, "manual": 3, "todo": 4, "none": 5}
    tints = {"automated": "DFF2E3", "delayed": "FFF4C2", "secondary": "FBE3D6", "manual": "E8EEF5"}
    for i, s in enumerate(sorted(as_dicts(), key=lambda s: (order[s["status"]], s["state"])), 2):
        ms = sorted({r["period"] for r in tot if r["state"] == s["state"]})
        cov = f"{ms[0]} to {ms[-1]}" if ms else ""
        vals = [s["state"], s["status"], cov, s["regulator"], s["products"], s["url"], s["cadence"], s["metrics"], s["notes"]]
        for c, v in enumerate(vals, 1):
            cell = wsrc.cell(row=i, column=c, value=v)
            cell.font = FL if c == 6 and str(v).startswith("http") else F
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        if s["status"] in tints:
            wsrc.cell(row=i, column=2).fill = PatternFill("solid", fgColor=tints[s["status"]])
        if s["url"].startswith("http"):
            wsrc.cell(row=i, column=6).hyperlink = s["url"].split()[0]
    wsrc.freeze_panes = "B2"

    # ------------------------------------------------------------ read me
    lines = [
        ("State online gambling tracker", FT),
        (f"Built {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC} from official state regulator reports.", FI),
        ("", F),
        ("HOW TO USE", FB),
        ("Latest Month - one row per state with its most recent month, hold, promo share and year-over-year change.", F),
        ("OSB ... / iGaming ... sheets - month x state grids with a chart of the largest states. Hold % sheets are formulas.", F),
        ("<ST> sheets - everything one state publishes, by month. Hover a column header to see the regulator's own label.", F),
        ("  Last column 'How this month was built': MT (weekly only) and WV's newest month come from weekly reports, split evenly by day into months. "
         "It shows how many days of the month the weeks cover, e.g. 'Weekly reports: 28 of 30 days'; yellow rows have missing days and are scaled up to the full month (estimates). "
         "Orange rows (AZ, CO, KS, KY, ME, MO) come from a secondary source, Covers.com, because those regulators' sites refuse automated downloads; Covers' figures are online + retail combined up to August 2025 and online only from September 2025. TN uses Covers (online handle) only for months its regulator's site fails to serve.", F),
        ("Market Share - FanDuel, DraftKings, BetMGM, Caesars, Fanatics, bet365 and RSI (Rush Street / BetRivers) share of GGR (and online sports handle), by state (latest month and last 12 months) and by month, "
         "in the states that report revenue by app. 'All other brands' = BetMGM, Caesars, bet365 and the rest.", F),
        ("By Company - GGR and handle by parent company (DraftKings, Flutter/FanDuel, BetMGM, ...) and their share of each state, latest month and last 12 months.", F),
        ("Company Trend - monthly GGR and share by parent company across the states that report by brand.", F),
        ("Operators - operator / licensee detail where the state publishes it, with brand and parent company (filter by state, month, operator).", F),
        ("Operator Map - every name a regulator reports, the brand and parent it maps to, and why. PA, IL and MD report casino licensees only; the app behind each licence is the tracker owner's mapping in data/operator_map_overrides.csv (PA's Penn National iGaming licence is split 30% BetMGM / 50% DraftKings / 15% Fanatics / 5% theScore by assumption).", F),
        ("Data - every statewide number with the regulator's wording and the exact source file.", F),
        ("Sources - all states, their regulator, link, cadence and update mode: automated (green), secondary (orange: Covers.com figures - AZ, CO, KS, KY, ME, MO; "
         "and TN as a fallback for months their regulator's site fails to serve), not covered.", F),
        ("", F),
        ("METRIC DEFINITIONS (normalised - states use different words; see each number's label)", FB),
        ("Handle - amount wagered. For iGaming this is total wagers, which recycle winnings (much larger than deposits).", F),
        ("GGR - gross gaming revenue: handle minus payouts, BEFORE promotional deductions.", F),
        ("Promo - promotional credits / free bets reported by the state (wagered or deducted - see label). "
         "MI promo is derived as gross minus adjusted gross receipts.", F),
        ("NGR / Taxable - the state's taxable, adjusted or net revenue after whatever promo deduction it allows. "
         "Where a state allows none (PA iGaming, OH), NGR equals GGR.", F),
        ("Tax - tax / payment due to the state for the month.", F),
        ("Hold % = GGR / Handle. Promo % of GGR = Promo / GGR.", F),
        ("", F),
        ("CAVEATS", FB),
        ("Yellow cells in the OSB grids: the state reports sports betting online + retail combined for that month.", F),
        ("States change report layouts; each month is re-scraped from the original file and stored with its source URL.", F),
        ("Blank cells mean not published - never zero-filled.", F),
    ]
    readme.column_dimensions["A"].width = 130
    for i, (t, f) in enumerate(lines, 1):
        c = readme.cell(row=i, column=1, value=t)
        c.font = f
        c.alignment = Alignment(wrap_text=True)

    # company sheets right after Latest Month; Operator Map next to Operators
    build_companies.add_market_share(wb, ops, wb.sheetnames.index("Latest Month") + 1)
    build_companies.add_by_company(wb, ops, wb.sheetnames.index("Market Share") + 1)
    build_companies.add_trend(wb, ops, wb.sheetnames.index("By Company") + 1)
    build_companies.add_operator_map(wb, ops)
    wb.move_sheet("Operator Map", offset=wb.sheetnames.index("Operators") + 1 - wb.sheetnames.index("Operator Map"))
    # sheet order: Read Me, Latest Month, By Company, Company Trend, grids, states, operators, map, data, sources
    wb.save(path)
    return path


if __name__ == "__main__":
    print(build())
