"""Maryland - Lottery and Gaming (MLGCA). One Excel workbook per month,
linked from each monthly sports wagering press release.

Files are found through the site's WordPress media API:
  https://www.mdgaming.com/wp-json/wp/v2/media?search=Sports Wagering Data
First sheet: a RETAIL block then a MOBILE block, one row per licensee for the
month (then an FYTD row). Columns after the month date:
  Handle | Prizes Paid | Hold % | Promotion Play | Other Deductions |
  Taxable Win | Contributions to the State | Expired Prizes
handle -> handle; handle - prizes -> ggr; promotion play -> promo;
taxable win -> ngr; contributions -> tax (15% retail, 20% mobile).
"""
import io
import json
import re
from datetime import datetime

import openpyxl

from ..common import Row, START_PERIOD, fetch

STATE = "MD"
API = ("https://www.mdgaming.com/wp-json/wp/v2/media?search=Sports%20Wagering%20Data"
       "&per_page=100&page={p}&_fields=source_url,date")


def _f(v):
    return float(v) if isinstance(v, (int, float)) else None


def parse(body, url):
    wb = openpyxl.load_workbook(io.BytesIO(body), data_only=True, read_only=True)
    ws = next((w for w in wb.worksheets if "SW Data" in w.title), wb.worksheets[0])
    rows, prod, period = [], None, None
    for r in ws.iter_rows(values_only=True):
        c = [x for x in r if x is not None and x != ""]
        if not c:
            continue
        if period is None and len(c) == 1 and isinstance(c[0], datetime):
            period = f"{c[0].year}-{c[0].month:02d}"
            continue
        if isinstance(c[0], str) and c[0].strip().upper() in ("RETAIL", "MOBILE"):
            prod = "retail_sb" if c[0].strip().upper() == "RETAIL" else "osb"
            continue
        if prod is None or len(c) < 9 or not isinstance(c[0], str) or not isinstance(c[1], datetime):
            continue
        name = c[0].strip()
        if re.match(r"(mobile and retail|combined)", name, re.I):
            continue
        p = f"{c[1].year}-{c[1].month:02d}"
        if p < START_PERIOD:
            continue
        handle, prizes, _, promo, _, taxable, contrib = c[2:9]
        if _f(handle) is None or _f(prizes) is None:
            continue
        op = "TOTAL" if name.lower().startswith("total") else name
        tax_lab = "Contribution to the State (15% of taxable win)" if prod == "retail_sb" else \
            "Contribution to the State (20% of taxable win)"
        for metric, v, lab in (("handle", _f(handle), "Handle (incl. free promotional wagers)"),
                               ("ggr", _f(handle) - _f(prizes), "DERIVED: Handle - Prizes Paid (the state's 'Hold')"),
                               ("promo", _f(promo), "Promotion Play (deductible free wagers)"),
                               ("ngr", _f(taxable), "Taxable Win"),
                               ("tax", _f(contrib), tax_lab)):
            if v is not None:
                rows.append(Row(STATE, p, prod, metric, v, url, operator=op, label=lab))
    return rows


def scrape():
    files = []
    for page in range(1, 5):
        try:
            d = json.loads(fetch(API.format(p=page), max_age_days=1, binary=False))
        except Exception:
            break
        if not isinstance(d, list) or not d:
            break
        files += [(x["date"], x["source_url"]) for x in d if x["source_url"].lower().endswith(".xlsx")]
        if len(d) < 100:
            break
    out = {}
    for date, u in sorted(files):  # oldest first, so a later (revised) upload wins
        if date[:7] < START_PERIOD:
            continue
        newest = date >= max(f[0] for f in files)[:7]
        for r in parse(fetch(u, max_age_days=1 if newest else None), u):
            out[(r.period, r.product, r.operator, r.metric)] = r
    # Older files have no total row: sum the licensees.
    sums = {}
    for (p, prod, op, m), r in out.items():
        if op != "TOTAL":
            k = (p, prod, "TOTAL", m)
            if k not in out:
                sums.setdefault(k, [0.0, r.source_url, r.label])[0] += r.value
    for (p, prod, op, m), (v, u, lab) in sums.items():
        out[(p, prod, op, m)] = Row(STATE, p, prod, m, v, u, label=lab + " (sum of licensees)")
    return list(out.values())
