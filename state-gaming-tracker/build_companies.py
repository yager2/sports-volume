"""Parent-company sheets for state_gaming_tracker.xlsx (called by build_workbook):

  By Company     GGR / handle by parent company x state for the latest month
                 and the last 12 months, with each company's share of every
                 state and of all states combined (+ share bar charts)
  Company Trend  monthly GGR by parent company over a fixed set of states,
                 with share-of-total columns and a share line chart
  Operator Map   every operator name a regulator reports -> brand -> parent,
                 and the basis for the mapping

Only rows whose brand is known go into company totals (see
tracker/operators.py): PA, IL and MD licensees are mapped to apps in data/operator_map_overrides.csv, and DE / RI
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

from tracker.operators import PARENT_ORDER, allocate, classify, in_rollup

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
    agg, gap = defaultdict(float), set()
    for r in ops:
        if r["product"] != product or r["metric"] != metric:
            continue
        for brand, parent, frac, _ in allocate(r["state"], r["operator"], r["product"]):
            if in_rollup(parent):
                agg[(r["state"], r["period"], parent)] += r["value"] * frac
            elif r["value"]:
                gap.add((r["state"], r["period"]))
    # a state-month with any unmapped revenue is left out entirely (a partial split
    # would overstate the apps that are mapped), unless it is all state-run/unmapped anyway
    return defaultdict(float, {k: v for k, v in agg.items() if (k[0], k[1]) not in gap})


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
        "basis: Operator Map sheet). PA, IL and MD report casino licensees, mapped to apps by the tracker owner "
        "(PA's Penn National iGaming licence split 30/50/15/5% BetMGM/DraftKings/Fanatics/theScore by assumption); DE and RI are state-run. Shares are Excel formulas.")).font = FI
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
        all_m = sorted(set().union(*by_state.values()))
        longest = max(len(v) for v in by_state.values())
        states = sorted(s for s, v in by_state.items() if (all_m[-1] in v or all_m[-2] in v) and len(v) >= 0.6 * longest)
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


# ---------------------------------------------------------------- market share
FOCUS = [("Flutter (FanDuel)", "FanDuel", "4EA8FF"), ("DraftKings", "DraftKings", "53B83A"),
         ("Fanatics", "Fanatics", "E0484E"), ("Rush Street (BetRivers)", "RSI (BetRivers)", "E0A030")]
FOCUS_IG = FOCUS[:2] + [("BetMGM (MGM/Entain JV)", "BetMGM", "B98AF0"), ("Caesars", "Caesars", "2BBFA4")] + FOCUS[2:3] + [("bet365", "bet365", "E87AB8")] + FOCUS[3:]
OTHERS = "All other brands"


def _states_and_months(agg):
    """Like-for-like state set (as in Company Trend) and the months all of them report."""
    by_state = defaultdict(set)
    for (s, p, _) in agg:
        by_state[s].add(p)
    all_m = sorted(set().union(*by_state.values()))
    longest = max(len(v) for v in by_state.values())
    # states with a long brand-level history that have posted one of the two latest months
    # (IL posts a month after the others), so the latest common month includes them
    states = sorted(s for s, v in by_state.items() if (all_m[-1] in v or all_m[-2] in v) and len(v) >= 0.6 * longest)
    months = sorted(p for p in all_m if all(p in by_state[x] for x in states))
    return states, months, by_state


def add_market_share(wb, ops, index):
    """Share of GGR (and online sports handle) for the focus companies: FanDuel,
    DraftKings, Fanatics, RSI (+ BetMGM and Caesars for iGaming). By state (latest
    month and last 12 months) and by month. Dollar cells are regulator figures;
    totals and shares are formulas."""
    ws = wb.create_sheet("Market Share", index)
    ws.cell(row=1, column=1, value="Market share: FanDuel, DraftKings, BetMGM, Caesars, Fanatics, bet365, RSI").font = FT
    ws.cell(row=2, column=1, value=(
        "Share of GGR (and, for online sports, handle = amount wagered) in states whose reports name the app. PA, IL and MD report casino "
        "licensees, mapped to apps by the tracker owner (PA's Penn National iGaming licence split 30/50/15/5% BetMGM/DraftKings/Fanatics/theScore "
        "by assumption). Online sports: BetMGM includes Borgata Sportsbook; Caesars includes Caesars Sportsbook and William Hill. iGaming: BetMGM includes Borgata and Party Poker (NJ); Caesars includes Caesars Palace, Horseshoe, Tropicana, Harrah's and "
        "William Hill; DraftKings includes Golden Nugget (GNOG) and Jackpocket; Delaware's state-run iGaming is counted to RSI (it runs on RSI's "
        "platform; Delaware reports net gaming revenue); CT iGaming = DraftKings + FanDuel (Mohegan Digital). West Virginia iGaming uses taxable "
        "revenue as GGR. Not included: RI (state-run sports) and states that publish statewide totals only. Left: $ (regulator figures); right: share (formulas).")).font = FI
    ws.column_dimensions["A"].width = 11
    for c in range(2, 20):
        ws.column_dimensions[L(c)].width = 13
    r = 4
    cfg = {}

    def setup(product):
        focus = FOCUS_IG  # same six named operators for online sports and online casino
        cfg["cols"] = [f[0] for f in focus] + [OTHERS]
        cfg["names"] = [f[1] for f in focus] + [OTHERS]
        cfg["colors"] = [f[2] for f in focus] + ["8C9C94"]
        k = len(cfg["cols"])
        cfg["k"], cfg["tot"], cfg["sh"] = k, 2 + k, 4 + k   # $ cols 2..1+k, total, gap, share cols

    def head(h, first="State"):
        _hdr(ws, h, 1, first)
        for j, nm in enumerate(cfg["names"]):
            _hdr(ws, h, 2 + j, f"{nm} $", fill=PatternFill("solid", fgColor=cfg["colors"][j]), font=FH)
            _hdr(ws, h, cfg["sh"] + j, f"{nm} %", fill=SUB, font=FB)
        _hdr(ws, h, cfg["tot"], "Total $")

    def line(rr, label, vals, bold=False):
        k, tc = cfg["k"], L(cfg["tot"])
        ws.cell(row=rr, column=1, value=label).font = FB if bold else F
        for j, v in enumerate(vals):  # vals empty for the 'All' row (SUM formulas already there)
            c = ws.cell(row=rr, column=2 + j, value=v)
            c.font, c.number_format = (FB if bold else F), MONEY
        c = ws.cell(row=rr, column=cfg["tot"], value=f"=SUM(B{rr}:{L(1 + k)}{rr})")
        c.font, c.number_format = FB, MONEY
        for j in range(k):
            c = ws.cell(row=rr, column=cfg["sh"] + j, value=f'=IF(${tc}{rr}=0,"",{L(2 + j)}{rr}/${tc}{rr})')
            c.font, c.number_format = (FB if bold else F), PCT

    def split(agg, states, periods):
        out, cols = [], cfg["cols"]
        for s in states:
            v = defaultdict(float)
            for (st, p, par), x in agg.items():
                if st == s and p in periods:
                    v[par if par in cols else OTHERS] += x
            out.append((s, [round(v[c], 2) for c in cols]))
        return out

    for product, metric, label in (("osb", "ggr", "Online sports betting"), ("osb", "handle", "Online sports betting"),
                                   ("igaming", "ggr", "iGaming")):
        agg = _aggregate(ops, product, metric)
        if product == "igaming":  # WV and DE publish net / taxable revenue by app only: used as GGR, as on the dashboard
            have = {k[0] for k in agg}
            agg.update({k: v for k, v in _aggregate(ops, product, "ngr").items() if k[0] not in have})
        if not agg:
            continue
        setup(product)
        k, cols, colors = cfg["k"], cfg["cols"], cfg["colors"]
        states, months, by_state = _states_and_months(agg)
        last = months[-1]
        ltm = months[-12:]
        mname = "GGR" if metric == "ggr" else "handle"
        ws.cell(row=r, column=1, value=f"{label}: share of {mname}").font = FS
        r += 1
        for title, periods, sts in (
                (f"By state, {last}", {last}, sorted((s for s in by_state if last in by_state[s]),
                                                    key=lambda s: -sum(x for (st, p, _), x in agg.items() if st == s and p == last))),
                (f"By state, 12 months {ltm[0]} to {last}", set(ltm), states)):
            ws.cell(row=r, column=1, value=title).font = FB
            head(r + 1)
            rows = split(agg, sts, periods)
            for i, (s, vals) in enumerate(rows):
                line(r + 2 + i, s, vals)
            tr = r + 2 + len(rows)
            ws.cell(row=tr, column=1, value="All").font = FB
            for j in range(k):
                c = ws.cell(row=tr, column=2 + j, value=f"=SUM({L(2 + j)}{r + 2}:{L(2 + j)}{tr - 1})")
                c.font, c.number_format = FB, MONEY
            line(tr, "All", [], bold=True)
            for c in range(1, cfg["sh"] + k):
                ws.cell(row=tr, column=c).fill = TOT
            for j in range(k):  # shade shares
                ws.conditional_formatting.add(f"{L(cfg['sh'] + j)}{r + 2}:{L(cfg['sh'] + j)}{tr - 1}",
                                              ColorScaleRule(start_type="num", start_value=0, start_color="FFFFFF",
                                                             end_type="num", end_value=1, end_color=colors[j]))
            r = tr + 2
        # monthly trend
        ws.cell(row=r, column=1, value=f"By month ({', '.join(states)}: every state with an app split each month, so the line is like-for-like)").font = FB
        head(r + 1, "Month")
        h = r + 1
        for i, p in enumerate(months):
            v = defaultdict(float)
            for s in states:
                for par in {par for (st, pp, par) in agg if st == s and pp == p}:
                    v[par if par in cols else OTHERS] += agg[(s, p, par)]
            line(h + 1 + i, p, [round(v[c], 2) for c in cols])
        end = h + len(months)
        ch = LineChart()
        ch.title = f"{label}: share of {mname} ({', '.join(states)})"
        ch.y_axis.title = f"Share of {mname}"
        for j in range(k - 1):  # focus companies (not 'All other brands')
            ch.add_data(Reference(ws, min_col=cfg["sh"] + j, min_row=h, max_row=end), titles_from_data=True)
            ch.series[j].graphicalProperties.line.solidFill = colors[j]
            ch.series[j].graphicalProperties.line.width = 28000
            ch.series[j].smooth = False
        ch.set_categories(Reference(ws, min_col=1, min_row=h + 1, max_row=end))
        ch.y_axis.number_format = "0%"
        ch.height, ch.width = 9, 22
        ch.roundedCorners = False
        ch.legend.overlay = False
        ch.legend.position = "b"
        ch.x_axis.delete = False
        ch.y_axis.delete = False
        ch.x_axis.tickLblSkip = 3
        ws.add_chart(ch, f"{L(cfg['sh'] + k + 1)}{h}")
        r = end + 3
    ws.freeze_panes = "B4"
    return ws
