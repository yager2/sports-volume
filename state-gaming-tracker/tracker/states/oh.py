"""Ohio - Casino Control Commission (OCCC). Sports gaming only (no iGaming).

Yearly workbook, one sheet per month, by proprietor:
  https://casinocontrol.ohio.gov/about/revenue-reports
  e.g. .../revenue-reports/2026/Sports/2026_Sports_Gaming_Revenue_Report10.xlsx

Columns: Total Gross Receipts | (-) Winnings Paid | (-) Voided Wagers |
         Promotional* | Revenue | Taxable Revenue
Mapping
  handle = Total Gross Receipts
  ggr    = Revenue  (= receipts - winnings - voids; Ohio does NOT deduct promos)
  promo  = Promotional* (reported for information; not deductible since 2024)
  ngr    = Taxable Revenue (Revenue floored at zero per operator)
  Subtotal rows: "Subtotal Type A Online" -> osb, "Subtotal Type B Retail" -> retail_sb
"""

import io
import re

import openpyxl

from ..common import Row, fetch, links, month_from_text, num, MONTHS, START_PERIOD

STATE = "OH"
INDEX = "https://casinocontrol.ohio.gov/about/revenue-reports"  # 404 since late 2026; files now on dam.assets.ohio.gov (DAM below)
COLS = {"total gross receipts": "handle", "revenue": "ggr", "promotional": "promo", "taxable revenue": "ngr"}


def _parse_ws(ws, year, url):
    out = []
    title = " ".join(str(c) for r in ws.iter_rows(min_row=1, max_row=3, values_only=True) for c in r if c)
    period = month_from_text(title) or (f"{year}-{MONTHS[ws.title.strip().lower()]:02d}"
                                        if ws.title.strip().lower() in MONTHS else None)
    if not period or period < START_PERIOD:
        return out
    header = None
    product = None
    for r in ws.iter_rows(values_only=True):
        if not r or r[0] is None:
            continue
        a = str(r[0]).strip()
        al = a.lower()
        if "online sports gaming" in al:
            product = "osb"
            continue
        if "retail sports gaming" in al:
            product = "retail_sb"
            continue
        if "proprietor" in al and "gross" in " ".join(str(x).lower() for x in r if x):
            header = {}
            for i, h in enumerate(r):
                h = re.sub(r"[\*\(\)\-]", "", str(h or "")).strip().lower()
                for k, m in COLS.items():
                    if h.startswith(k) and (k != "revenue" or h == "revenue"):
                        header[i] = (m, str(r[i]))
            continue
        if not header or not product:
            continue
        is_total = al.startswith("subtotal")
        if al.startswith(("statewide", "total")) and not is_total:
            continue
        for i, (m, lab) in header.items():
            v = num(r[i]) if i < len(r) else None
            if v is not None:
                out.append(Row(STATE, period, product, m, v, url, "TOTAL" if is_total else a, lab))
    return out


DAM = "https://dam.assets.ohio.gov/raw/upload/casinocontrol.ohio.gov/revenue-reports/{y}/Sports/{y}_Sports_Gaming_Revenue_Report{m:02d}.xlsx"


def _regulator():
    """The Commission moved its files to the state's asset server (dam.assets.ohio.gov) in
    late 2026; the old casinocontrol.ohio.gov pages return 404. Each year has one cumulative
    workbook named after its latest month (Report10 = sheets January..October), so for each
    year take the highest-numbered workbook that exists."""
    import datetime
    rows = []
    for year in range(int(START_PERIOD[:4]), datetime.date.today().year + 1):
        for m in range(12, 0, -1):
            u = DAM.format(y=year, m=m)
            try:
                data = fetch(u, max_age_days=1)
            except FileNotFoundError:
                continue
            wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
            for ws in wb.worksheets:
                if ws.title.strip().lower() in MONTHS:
                    rows += _parse_ws(ws, year, u)
            break
    if not rows:
        raise FileNotFoundError("no Ohio sports workbook found on dam.assets.ohio.gov")
    seen, out = set(), []
    for r in rows:
        k = (r.period, r.product, r.operator, r.metric)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def scrape():
    """Regulator first; Covers.com (secondary) fills newer months if the site fails."""
    from ..secondary import fallback
    return fallback(STATE, "Ohio", "Ohio Casino Control Commission", _regulator, metrics=("handle", "ggr"),
                    note=" Covers' Ohio GGR ran about 4% above the Commission's in Feb-Sep 2026; handle matched exactly.")
