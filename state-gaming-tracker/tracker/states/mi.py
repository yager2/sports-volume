"""Michigan - Gaming Control Board (MGCB).

Yearly Excel workbooks (one column group per operator, one row per month):
  https://www.michigan.gov/mgcb/detroit-casinos/resources/revenues-and-wagering-tax-information
    "<YYYY> Internet Gaming Revenues and Taxes Excel"
    "<YYYY> Internet Sports Betting Revenues and Taxes Excel"
    "<YYYY> Retail Sports Betting Revenues and Taxes Excel" (Detroit casinos)

Mapping (operator = the platform provider row, e.g. "BetMGM", "FanDuel")
  osb      handle = "Total Handle", ggr = "Gross Sports Betting Receipts",
           ngr = "Adjusted Gross Sports Betting Receipts", tax = state tax/payment
  igaming  ggr = "Gross Receipts", ngr = "Adjusted Gross Receipts", tax = state tax
  promo    DERIVED = gross - adjusted gross. Michigan's adjusted gross
           deducts free play / promotional credits (plus small adjustments
           such as uncollectible amounts), so this is the closest public
           measure of promo spend. Labelled "derived" in the data.
"""

import io
import re

import openpyxl

from ..common import Row, fetch, links, num, ym, MONTHS, START_PERIOD

STATE = "MI"
BASE = "https://www.michigan.gov"
INDEX = BASE + "/mgcb/detroit-casinos/resources/revenues-and-wagering-tax-information"


def _metric(h: str, product: str):
    h = re.sub(r"\s+", " ", str(h or "")).lower()
    if "handle" in h:
        return "handle"
    if "adjusted gross" in h:
        return "ngr"
    if "gross" in h and "receipt" in h:
        return "ggr"
    if ("tax" in h or "payment" in h) and "state" in h:
        return "tax"  # state share only; city / tribal-jurisdiction payments are excluded
    return None


def _parse_sheet(ws, year: int, product: str, url: str) -> list[Row]:
    rows = list(ws.iter_rows(values_only=True))
    hdr_i = next(i for i, r in enumerate(rows) if r and str(r[0]).strip().lower() == "month")
    prov_i = next((i for i, r in enumerate(rows[:hdr_i]) if r and "platform" in str(r[0]).lower()), None)
    op_i = next((i for i, r in enumerate(rows[:hdr_i]) if r and str(r[0]).strip().lower().startswith("operator")), None)
    hdr = rows[hdr_i]
    names = {}
    cur = None
    for c in range(1, len(hdr)):
        if hdr[c] is None:
            continue
        m = _metric(hdr[c], product)
        # a new operator group starts where the first metric repeats
        if cur is None or m == _metric(hdr[1], product):
            n = None
            for src in (prov_i, op_i):
                if src is not None and c < len(rows[src]) and rows[src][c]:
                    n = str(rows[src][c]).strip()
                    break
            cur = n or f"col{c}"
        names[c] = (cur, m)
    out = []
    for r in rows[hdr_i + 1:]:
        if not r or not isinstance(r[0], str) or r[0].strip().lower() not in MONTHS:
            continue
        period = ym(year, MONTHS[r[0].strip().lower()])
        if period < START_PERIOD:
            continue
        for c, (op, m) in names.items():
            v = num(r[c]) if c < len(r) else None
            if m and v is not None:
                is_total = op.lower() == "total" or op.lower().startswith("all ")
                out.append(Row(STATE, period, product, m, v, url, "TOTAL" if is_total else op,
                               str(hdr[c]).replace("\n", " ").strip() + (f" ({op})" if is_total else "")))
    return out


def scrape():
    html = fetch(INDEX, max_age_days=0.5, binary=False)
    rows = []
    seen = set()
    for pat, product in [(r"Internet-Gaming---\d{4}\.xlsx|Internet_Gaming", "igaming"),
                         (r"Internet-Sports-Betting---\d{4}\.xlsx|Internet_Sports_Betting", "osb")]:
        for u in links(html, pat, BASE):
            wb = openpyxl.load_workbook(io.BytesIO(fetch(u, max_age_days=1)), data_only=True)
            for ws in wb.worksheets:
                m = re.search(r"(20\d\d)", ws.title)
                if not m or int(m.group(1)) < int(START_PERIOD[:4]):
                    continue
                key = (product, m.group(1))
                if key in seen:  # each year appears in two workbooks; the newer file wins
                    continue
                seen.add(key)
                rows += _parse_sheet(ws, int(m.group(1)), product, u)
    # statewide totals: the "All ... Operators" column when present, else sum of operators
    have = {(r.period, r.product, r.metric) for r in rows if r.operator == "TOTAL"}
    acc = {}
    for r in rows:
        if r.operator == "TOTAL" or (r.period, r.product, r.metric) in have:
            continue
        k = (r.period, r.product, r.metric)
        acc.setdefault(k, [0.0, r.source_url, r.label])[0] += r.value
    for (p, prod, met), (v, u, lab) in acc.items():
        rows.append(Row(STATE, p, prod, met, v, u, "TOTAL", lab + " (sum of operators)"))
    # derived promo / deductions
    tot = {(r.period, r.product, r.metric): r for r in rows if r.operator == "TOTAL"}
    for (p, prod, met), r in list(tot.items()):
        if met == "ggr" and (p, prod, "ngr") in tot:
            d = r.value - tot[(p, prod, "ngr")].value
            rows.append(Row(STATE, p, prod, "promo", d, r.source_url, "TOTAL",
                            "DERIVED: Gross Receipts - Adjusted Gross Receipts (free play + other deductions)"))
    # drop future months (blank rows -> no values) handled by num(); drop all-zero months
    live = {(r.period, r.product) for r in rows if r.operator == "TOTAL" and r.metric == "ggr" and r.value}
    return [r for r in rows if (r.period, r.product) in live]
