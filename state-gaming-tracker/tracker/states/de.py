"""Delaware - Delaware Lottery. iGaming (3 casinos, one platform) and the
Sports Lottery (sportsbooks at the 3 casinos + lottery retailers; online
included, as Delaware's mobile sportsbook is run through the same casinos).

HTML tables, one page per fiscal year (FY 2027 = Jul 2026 - Jun 2027):
  iGaming: https://www.delottery.com/More/iGaming/Revenue-Distribution/Monthly-Proceeds-And-Distribution-Financial-Year/<FY>
  Sports:  https://www.delottery.com/Sports-Lottery/Sportsbooks/Monthly-Proceeds-And-Distribution-Financial-Year/<FY>

iGaming (calendar months), per game type and casino:
  handle = "iGaming Tables Bets" / "iGaming Video Bets"
  promo  = "Promo/Adj Deduction"
  ngr    = "Net Gaming Revenue" (= bets - promo - win), "Poker Revenue",
           "Total Net Gaming Revenue"
  ggr    = DERIVED: NGR + promo (bets - player win)
Sports (Lottery accounting periods of 4-5 weeks; filed under the month in
which the period ENDS, e.g. "08/31/26 - 09/27/26" -> 2026-09):
  handle = "Sports Sales"; ggr = DERIVED Sports Sales - Amount Won;
  tax    = "State Share". ("Net Proceeds" is after vendor fees, not promos,
           so it is not used as NGR.)
"""

import html as _html
import re
from datetime import date

from ..common import Row, fetch, month_from_text, num, START_PERIOD

STATE = "DE"
IG = "https://www.delottery.com/More/iGaming/Revenue-Distribution/Monthly-Proceeds-And-Distribution-Financial-Year/{}"
SB = "https://www.delottery.com/Sports-Lottery/Sportsbooks/Monthly-Proceeds-And-Distribution-Financial-Year/{}"

IG_SECTIONS = {"iGaming Tables": "igaming_tables", "iGaming Video": "igaming_slots"}


def _table(html):
    rows = []
    for tb in re.findall(r"<table.*?</table>", html, re.S):
        for tr in re.findall(r"<tr.*?</tr>", tb, re.S):
            cells = [_html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                     for c in re.findall(r"<t[hd].*?</t[hd]>", tr, re.S)]
            rows.append(cells)
    return rows


OPS = {"delaware park": "Delaware Park", "bally's dover": "Bally's Dover",
       "harrington": "Harrington", "retailers": "Retailers", "total": "TOTAL"}


def _columns(header):
    """{column index: operator} from the header row; 'Total' -> TOTAL."""
    return {i: OPS.get(h.lower().replace("’", "'"), h.title())
            for i, h in enumerate(header) if i >= 2 and h}


def _sb_period(cell):
    """'07/01/26 - 07/26/26' | '7/30/2023' | 'July 2024' -> YYYY-MM of the end date."""
    ds = re.findall(r"(\d{1,2})/\d{1,2}/(\d{2,4})", cell)
    if ds:
        mo, yr = ds[-1]
        yr = int(yr) + (2000 if len(yr) == 2 else 0)
        return f"{yr}-{int(mo):02d}"
    return month_from_text(cell)


CANON = ["iGaming Tables Bets", "iGaming Video Bets", "Promo/Adj Deduction", "Net Gaming Revenue",
         "Poker Revenue", "Total Net Gaming Revenue", "Sports Sales", "State Share", "Amount Won",
         "iGaming Tables Win", "iGaming Video Win"]


def _canon(label):
    """Older pages are in upper case: map back to the current wording."""
    lab = re.sub(r"\s+", " ", label).strip()
    return next((c for c in CANON if c.lower() == lab.lower()), lab)


def parse_igaming(html, url):
    rows, cols, period, section = [], {}, None, None
    for cells in _table(html):
        if not cells:
            continue
        cells = [cells[0]] + [c if i != 1 else _canon(c) for i, c in enumerate(cells) if i >= 1]
        if cells[0].lower() == "month ending":
            cols = _columns(cells)
            continue
        if cells[0]:
            period = month_from_text(re.sub(r"-(\d\d)$", r" 20\1", cells[0]))  # "July-26"
        lab = cells[1] if len(cells) > 1 else ""
        if not period or period < START_PERIOD or not lab:
            continue
        for key, prod in IG_SECTIONS.items():
            if lab.startswith(key):
                section = prod
        metric = prod = None
        if lab.endswith(" Bets"):
            prod, metric = section, "handle"
        elif lab.startswith("Promo"):
            prod, metric = section, "promo"
        elif lab == "Net Gaming Revenue":
            prod, metric = section, "ngr"
        elif lab == "Poker Revenue":
            prod, metric = "igaming_poker", "ngr"
        elif lab == "Total Net Gaming Revenue":
            prod, metric = "igaming", "ngr"
        if not metric or not prod:
            continue
        for i, op in cols.items():
            v = num(cells[i]) if i < len(cells) else None
            if v is not None:
                rows.append(Row(STATE, period, prod, metric, v, url, operator=op, label=lab))
    # roll-ups: total handle / promo; igaming GGR = Total Net Gaming Revenue
    idx = {(r.period, r.product, r.operator, r.metric): r.value for r in rows}
    for (p, prod, op, m), v in list(idx.items()):
        if m != "ngr":
            continue
        if prod in IG_SECTIONS.values():
            promo = idx.get((p, prod, op, "promo"), 0)
            rows.append(Row(STATE, p, prod, "ggr", v + promo, url, operator=op,
                            label="DERIVED: Net Gaming Revenue + Promo/Adj Deduction (= bets - win)"))
        if prod == "igaming_poker":
            rows.append(Row(STATE, p, prod, "ggr", v, url, operator=op, label="Poker Revenue (rake)"))
        if prod == "igaming":
            parts = [x for x in IG_SECTIONS.values()]
            for metric in ("handle", "promo"):
                vals = [idx.get((p, s, op, metric)) for s in parts]
                if all(x is not None for x in vals):
                    rows.append(Row(STATE, p, "igaming", metric, sum(vals), url, operator=op,
                                    label=f"Tables + Video {metric}"))
            # GGR for Delaware = the Lottery's reported "Total Net Gaming Revenue"
            # (tables + video + poker, after promo deductions), as the user asked.
            rows.append(Row(STATE, p, "igaming", "ggr", v, url, operator=op,
                            label="Total Net Gaming Revenue (reported; after promo deductions)"))
    return rows


def parse_sports(html, url):
    rows, cols, period = [], {}, None
    got = {}
    for cells in _table(html):
        if not cells:
            continue
        cells = [cells[0]] + [c if i != 1 else _canon(c) for i, c in enumerate(cells) if i >= 1]
        if cells[0].lower() in ("accounting month", "month ending"):
            cols = _columns(cells)
            continue
        if cells[0]:
            period = _sb_period(cells[0])
        lab = cells[1] if len(cells) > 1 else ""
        if not period or period < START_PERIOD:
            continue
        metric = {"Sports Sales": "handle", "State Share": "tax", "Amount Won": "won"}.get(lab)
        if not metric:
            continue
        for i, op in cols.items():
            v = num(cells[i]) if i < len(cells) else None
            if v is None:
                continue
            got[(period, op, metric)] = v
            if metric != "won":
                rows.append(Row(STATE, period, "sb_total", metric, v, url, operator=op,
                                label=lab + f" (Lottery accounting period {cells[0] or ''})".replace(" ()", "")))
    for (p, op, m), v in got.items():
        if m == "won" and (p, op, "handle") in got:
            rows.append(Row(STATE, p, "sb_total", "ggr", got[(p, op, "handle")] - v, url, operator=op,
                            label="DERIVED: Sports Sales - Amount Won"))
    return rows


def scrape():
    today = date.today()
    last_fy = today.year + (1 if today.month >= 7 else 0)
    rows = []
    for fy in range(int(START_PERIOD[:4]), last_fy + 1):
        for tmpl, parser in ((IG, parse_igaming), (SB, parse_sports)):
            u = tmpl.format(fy)
            try:
                html = fetch(u, max_age_days=0.5 if fy >= last_fy - 1 else 30, binary=False)
            except FileNotFoundError:
                continue
            rows += parser(html, u)
    return rows
