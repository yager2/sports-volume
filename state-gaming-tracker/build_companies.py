"""Parent-company sheets for state_gaming_tracker.xlsx (called by build_workbook):

  By Company     GGR / handle by parent company x state for the latest month
                 and the last 12 months, with each company's share of every
                 state and of all states combined (+ share bar charts)
  Company Trend  monthly GGR by parent company over a fixed set of states,
                 with share-of-total columns and a share line chart
  Operator Map   every operator name a regulator reports -> brand -> parent,
                 and the basis for the mapping

Only rows whose brand is known go into company totals (see
tracker/operators.py): PA and IL report casino licensees only, and DE / RI
are state-run, so they are listed in Operator Map but not rolled up.
Dollar cells are regulator figures summed in Python; totals and shares are
Excel formulas.
"""

from collections import defaultdict

from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.series import SeriesLabel
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

from tracker.operators import PARENT_ORDER, classify, in_rollup

FONT = "Arial"
F = Font(name=FONT, size=10)
FB = Font(name=FONT, size=10, bold=True)
FH = Font(name=FONT, size=10, bold=True, color="FFFFFF")
FT = Font(name=FONT, size=14, bold=True)
FS = Font(name=FONT, size=12, bold=True, color="1F3864")
FI = Font(name=FONT, size=9, italic=True, color="7F7F7F")
HDR = PatternFill("solid", fgColor="1F3864")
SUB = PatternFill("solid", fgColor="D9E1F2")
TOT = PatternFill("solid", fgColor="F2F2F2")
MONEY = '$#,##0;($#,##0);"-"'
PCT = '0.0%;(0.0%);"-"'
WRAP = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _hdr(ws, r, c, v, fill=HDR, font=FH):
    cell = ws.cell(row=r, column=c, value=v)
    cell.font, cell.fill, cell.alignment = font, fill, WRAP
    return cell


def _aggregate(ops, product, metric):
    """{(state, period, parent): value} over rows whose brand is known."""
    agg = defaultdict(float)
    for r in ops:
        if r["product"] != product or r["metric"] != metric:
            continue
        brand, parent, _ = classify(r["state"], r["operator"], r["product"])
        if in_rollup(parent):
            agg[(r["state"], r["period"], parent)] += r["value"]
    return agg


def _parents(present):
    return [p for p in PARENT_ORDER if p in present] + sorted(present - set(PARENT_ORDER))


def _block(ws, r0, title, agg, periods, note):
    """Parent x state table for the sum over `periods`. Returns (next row,
    (first data row, last data row, all-states-share column))."""
    states = sorted({s for (s, p, _) in agg if p in periods})
    parents = _parents({par for (s, p, par) in agg if p in periods})
    ns = len(states)
    ws.cell(row=r0, column=1, value=title).font = FS
    ws.cell(row=r0 + 1, column=1, value=note).font = FI
    h = r0 + 2
    _hdr(ws, h, 1, "Parent company")
    for j, st in enumerate(states):
        _hdr(ws, h, 2 + j, st)
    c_all = 2 + ns
    _hdr(ws, h, c_all, "All states ($)")
    _hdr(ws, h, c_all + 1, "Share, all states")
    for j, st in enumerate(states):
        _hdr(ws, h, c_all + 2 + j, f"{st} share", fill=SUB, font=FB)
    first = h + 1
    last = first + len(parents) - 1
    tot_r = last + 1
    for i, par in enumerate(parents):
        r = first + i
        ws.cell(row=r, column=1, value=par).font = F
        for j, st in enumerate(states):
            v = sum(agg.get((st, p, par), 0) for p in periods)
            has = any((st, p, par) in agg for p in periods)
            c = ws.cell(row=r, column=2 + j, value=round(v, 2) if has else None)
            c.font, c.number_format = F, MONEY
        c = ws.cell(row=r, column=c_all, value=f"=SUM({L(2)}{r}:{L(1 + ns)}{r})")
        c.font, c.number_format = FB, MONEY
        c = ws.cell(row=r, column=c_all + 1,
                    value=f"=IF({L(c_all)}${tot_r}=0,\"\",{L(c_all)}{r}/{L(c_all)}${tot_r})")
        c.font, c.number_format = FB, PCT
        for j in range(ns):
            col = L(2 + j)
            c = ws.cell(row=r, column=c_all + 2 + j,
                        value=f"=IF(OR({col}{r}=\"\",{col}${tot_r}=0),\"\",{col}{r}/{col}${tot_r})")
            c.font, c.number_format = F, PCT
    ws.cell(row=tot_r, column=1, value="Total (brands known)").font = FB
    for c in range(2, c_all + 1):
        cell = ws.cell(row=tot_r, column=c, value=f"=SUM({L(c)}{first}:{L(c)}{last})")
        cell.font, cell.number_format, cell.fill = FB, MONEY, TOT
    ws.cell(row=tot_r, column=1).fill = TOT
    # months actually included per state
    mr = tot_r + 1
    ws.cell(row=mr, column=1, value="Months included").font = FI
    for j, st in enumerate(states):
        got = sorted({p for (s, p, _) in agg if s == st and p in periods})
        txt = str(len(got)) if len(got) == len(periods) else f"{len(got)} of {len(periods)}" + \
            (f" (from {got[0]})" if got else "")
        c = ws.cell(row=mr, column=2 + j, value=txt)
        c.font, c.alignment = FI, Alignment(horizontal="center", wrap_text=True)
    if ns:
        rng = f"{L(c_all + 2)}{first}:{L(c_all + 1 + ns)}{last}"
        ws.conditional_formatting.add(rng, ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF",
                                                          end_type="max", end_color="5B9BD5"))
    return mr + 3, (first, last, c_all + 1)


def _share_bar(ws, title, first, last, share_col, anchor):
    ch = BarChart()
    ch.type = "bar"
    ch.title = title
    ch.style = 10
    ch.add_data(Reference(ws, min_col=share_col, min_row=first - 1, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=first, max_row=last))
    ch.y_axis.number_format = "0%"
    ch.y_axis.majorGridlines = None
    ch.x_axis.scaling.orientation = "maxMin"  # largest company on top
    ch.legend = None
    ch.height, ch.width = 8, 14
    ch.roundedCorners = False
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ws.add_chart(ch, anchor)


def add_by_company(wb, ops, index):
    ws = wb.create_sheet("By Company", index)
    ws.column_dimensions["A"].width = 32
    for c in range(2, 30):
        ws.column_dimensions[L(c)].width = 13
    ws.cell(row=1, column=1, value="Revenue by parent company").font = FT
    ws.cell(row=2, column=1, value=(
        "Sum of the operator / brand rows each regulator publishes, grouped by parent company (mapping and its "
        "basis: Operator Map sheet). Only states that publish brand-level figures are included: PA and IL report "
        "casino licensees only, DE and RI are state-run, NY/MA/MD etc. are manual-entry. Shares are Excel formulas.")).font = FI
    ws.cell(row=2, column=1).alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells("A2:P2")
    ws.row_dimensions[2].height = 42

    r = 4
    charts = []
    for product, metric, label in (("osb", "ggr", "Online sports betting GGR"),
                                   ("osb", "handle", "Online sports betting handle"),
                                   ("igaming", "ggr", "iGaming GGR")):
        agg = _aggregate(ops, product, metric)
        if not agg:
            continue
        months = sorted({p for (_, p, _) in agg})
        # latest month = newest month that the most states have reported
        cnt = defaultdict(set)
        for (s, p, _) in agg:
            cnt[p].add(s)
        best = max(len(v) for v in cnt.values())
        latest = max(p for p in months if len(cnt[p]) >= best - 1)
        i = months.index(latest)
        ltm = months[max(0, i - 11):i + 1]
        r, (f1, l1, sc1) = _block(ws, r, f"{label} - {latest}", agg, [latest],
                                  f"Single month {latest}.")
        r, (f2, l2, sc2) = _block(ws, r, f"{label} - last 12 months ({ltm[0]} to {ltm[-1]})", agg, ltm,
                                  "Sum of the 12 months; 'Months included' shows where a state has fewer.")
        charts.append((f"{label}: share, last 12 months", f2, l2, sc2))
    # charts to the right of the widest table
    col = ws.max_column + 2
    for k, (t, f, l, sc) in enumerate(charts):
        _share_bar(ws, t, f, l, sc, f"{L(col)}{4 + k * 18}")
    ws.freeze_panes = "B4"
    return ws


def add_trend(wb, ops, index):
    ws = wb.create_sheet("Company Trend", index)
    ws.column_dimensions["A"].width = 11
    ws.cell(row=1, column=1, value="Monthly GGR by parent company").font = FT
    r = 3
    for product, label in (("osb", "Online sports betting GGR"), ("igaming", "iGaming GGR")):
        agg = _aggregate(ops, product, "ggr")
        if not agg:
            continue
        by_state = defaultdict(set)
        for (s, p, _) in agg:
            by_state[s].add(p)
        # fixed state set: states with brand data in the latest month; window
        # starts when all of them report, so shares are like-for-like
        latest = max(p for v in by_state.values() for p in v)
        longest = max(len(v) for v in by_state.values())
        states = sorted(s for s, v in by_state.items() if latest in v and len(v) >= 0.6 * longest)
        dropped = sorted(s for s, v in by_state.items() if s not in states)
        start = max(min(by_state[s]) for s in states)
        months = sorted({p for s in states for p in by_state[s] if p >= start and
                         all(p in by_state[x] for x in states)})
        parents = _parents({par for (s, p, par) in agg if s in states and p in months})
        n = len(parents)
        ws.cell(row=r, column=1, value=f"{label} by parent company").font = FS
        ws.cell(row=r + 1, column=1, value=(
            f"States: {', '.join(states)} (each reports by brand every month from {months[0]}). "
            + (f"Left out for a like-for-like history (shorter brand-level history): {', '.join(dropped)}. " if dropped else "")
            + "Left: $ (regulator figures). Right: share of the month's total (formulas).")).font = FI
        h = r + 2
        _hdr(ws, h, 1, "Month")
        for j, par in enumerate(parents):
            _hdr(ws, h, 2 + j, par)
            _hdr(ws, h, 4 + n + j, par, fill=SUB, font=FB)
            ws.column_dimensions[L(2 + j)].width = 14
            ws.column_dimensions[L(4 + n + j)].width = 11
        _hdr(ws, h, 2 + n, "Total")
        ws.column_dimensions[L(2 + n)].width = 15
        for i, p in enumerate(months):
            rr = h + 1 + i
            ws.cell(row=rr, column=1, value=p).font = F
            for j, par in enumerate(parents):
                v = sum(agg.get((s, p, par), 0) for s in states)
                c = ws.cell(row=rr, column=2 + j, value=round(v, 2))
                c.font, c.number_format = F, MONEY
                c = ws.cell(row=rr, column=4 + n + j,
                            value=f"=IF(${L(2 + n)}{rr}=0,\"\",{L(2 + j)}{rr}/${L(2 + n)}{rr})")
                c.font, c.number_format = F, PCT
            c = ws.cell(row=rr, column=2 + n, value=f"=SUM(B{rr}:{L(1 + n)}{rr})")
            c.font, c.number_format = FB, MONEY
        last = h + len(months)
        ch = LineChart()
        ch.title = f"{label}: share by parent company ({', '.join(states)})"
        ch.y_axis.title = "Share of GGR"
        ch.x_axis.title = "Month"
        for j in range(min(n, 8)):  # the 8 largest groups; the rest stay in the table
            ch.add_data(Reference(ws, min_col=4 + n + j, min_row=h, max_row=last), titles_from_data=True)
        ch.set_categories(Reference(ws, min_col=1, min_row=h + 1, max_row=last))
        ch.y_axis.number_format = "0%"
        ch.height, ch.width = 10, 24
        ch.roundedCorners = False
        ch.legend.overlay = False
        ch.legend.position = "r"
        ch.x_axis.delete = False
        ch.y_axis.delete = False
        ch.x_axis.tickLblSkip = 3
        ws.add_chart(ch, f"{L(5 + 2 * n)}{h}")
        r = last + 4
    ws.freeze_panes = "B3"
    return ws


def add_operator_map(wb, ops):
    ws = wb.create_sheet("Operator Map")
    heads = ["State", "Product", "Name as reported", "Brand", "Parent company", "In company totals?",
             "Basis for mapping", "First month", "Last month"]
    for c, v in enumerate(heads, 1):
        _hdr(ws, 1, c, v)
    for c, w in enumerate([7, 10, 44, 34, 30, 12, 90, 11, 11], 1):
        ws.column_dimensions[L(c)].width = w
    seen = {}
    for r in ops:
        prod = "igaming" if r["product"].startswith("igaming") else r["product"]
        k = (r["state"], prod, r["operator"])
        lo, hi = seen.get(k, (r["period"], r["period"]))
        seen[k] = (min(lo, r["period"]), max(hi, r["period"]))
    for i, ((st, prod, name), (lo, hi)) in enumerate(sorted(seen.items()), 2):
        brand, parent, basis = classify(st, name, prod)
        vals = [st, prod, name, brand, parent, "yes" if in_rollup(parent) else "no", basis, lo, hi]
        for c, v in enumerate(vals, 1):
            ws.cell(row=i, column=c, value=v).font = F
    ws.auto_filter.ref = f"A1:I{len(seen) + 1}"
    ws.freeze_panes = "A2"
    return ws
