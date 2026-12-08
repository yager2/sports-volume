"""Louisiana - Louisiana State Police, Gaming Enforcement Division (Gaming
Audit). Mobile and retail sports wagering, published as separate files.

Index: https://lsp.org/about/leadershipsections/bureau-of-investigation/gaming-enforcement-division/gaming-revenue-reports/
Files: /media/<id>/fy27_mobile_sb_2026_08.xlsx, .../fy27_retail_sb_2026_10.xlsx (+ PDF twins)
The newest xlsx of each kind holds one sheet per fiscal year ("FY27", "FY26",
...) with a row per month, so only the latest file is needed for history.

Columns:
  handle = Wagers Written
  promo  = Promo Deduct. (shown negative; stored positive)
  ngr    = Net Proceeds (after promo deduction; the taxable base)
  ggr    = DERIVED: Net Proceeds + promo
  tax    = Taxes Paid (as reported; the mobile rate rose from 15% to 21.5% on 1 Aug 2025)
Months for which a PDF is posted but no xlsx yet are not read.
"""

import io
import re
from datetime import datetime

import openpyxl

from ..common import Row, fetch, links, START_PERIOD

STATE = "LA"
INDEX = ("https://lsp.org/about/leadershipsections/bureau-of-investigation/"
         "gaming-enforcement-division/gaming-revenue-reports/")
COLS = {"wagers written": "handle", "promo deduct.": "promo", "net proceeds": "ngr", "taxes paid": "tax"}


def _latest(urls, kind):
    best, key = None, None
    for u in urls:
        name = u.rsplit("/", 1)[-1].lower()
        if f"_{kind}_sb_" not in name or not name.endswith(".xlsx"):
            continue
        m = re.search(r"(20\d\d)[_-](\d\d)", name)
        if m and (key is None or (m.group(1), m.group(2)) > key):
            best, key = u, (m.group(1), m.group(2))
    return best


def parse(body, url, product):
    wb = openpyxl.load_workbook(io.BytesIO(body), data_only=True, read_only=True)
    rows = {}
    for ws in wb.worksheets:
        if not re.fullmatch(r"FY\s?\d\d", ws.title.strip()):
            continue
        cols = {}
        for r in ws.iter_rows(values_only=True):
            if not cols:
                for i, h in enumerate(r):
                    h = re.sub(r"\s+", " ", str(h or "")).strip().lower()
                    h = re.sub(r"\s*\d+$", "", h)  # footnote digit: "Taxes Paid 1"
                    if h in COLS:
                        cols[i] = COLS[h]
                continue
            if not isinstance(r[0], datetime):
                continue
            period = f"{r[0].year}-{r[0].month:02d}"
            if period < START_PERIOD:
                continue
            vals = {m: r[i] for i, m in cols.items() if isinstance(r[i], (int, float))}
            if not vals.get("handle"):
                continue
            vals["promo"] = abs(vals.get("promo", 0))
            if "ngr" in vals:
                vals["ggr"] = vals["ngr"] + vals["promo"]
            for m, v in vals.items():
                lab = {"handle": "Wagers Written", "promo": "Promo Deduct.", "ngr": "Net Proceeds (taxable)",
                       "tax": "Taxes Paid", "ggr": "DERIVED: Net Proceeds + Promo Deduct."}[m]
                rows[(period, m)] = Row(STATE, period, product, m, round(v, 2), url,
                                        label=f"{lab} (sheet {ws.title})")
    return list(rows.values())


def scrape():
    html = fetch(INDEX, max_age_days=0.5, binary=False)
    urls = links(html, r"_sb_.*\.xlsx$", "https://lsp.org")
    rows = []
    for kind, product in (("mobile", "osb"), ("retail", "retail_sb")):
        u = _latest(urls, kind)
        if u:
            rows += parse(fetch(u, max_age_days=7), u, product)
    return rows
