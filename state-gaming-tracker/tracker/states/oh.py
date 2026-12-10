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
INDEX = "https://casinocontrol.ohio.gov/about/revenue-reports"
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


def _regulator():
    html = fetch(INDEX, max_age_days=0.5, binary=False)
    rows = []
    for u in links(html, r"Sports.*\.xlsx$", "https://casinocontrol.ohio.gov"):
        y = re.search(r"(20\d\d)", u.split("/")[-1]) or re.search(r"/(20\d\d)/", u)
        year = int(y.group(1))
        if year < int(START_PERIOD[:4]):
            continue
        wb = openpyxl.load_workbook(io.BytesIO(fetch(u, max_age_days=1)), data_only=True)
        for ws in wb.worksheets:
            if ws.title.strip().lower() in MONTHS:
                rows += _parse_ws(ws, year, u)
    # keep the newest file's figure if a month appears in two workbooks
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
