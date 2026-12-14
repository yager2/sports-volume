"""Indiana - Gaming Commission (IGC). Sports wagering (no iGaming).

Monthly workbook (stable URL):
  https://www.in.gov/igc/files/reports/<YYYY>/<YYYY>-<MM>-Revenue.xlsx
  index: https://www.in.gov/igc/publications/monthly-revenue/  (links are read from here;
         the file name is not always the pattern above)
Sheets used:
  "7 SW Tax Summary" - statewide Handle, Taxable AGR, Tax (online + retail)
  "8 SW Details"     - per casino: each online skin ("AS - Sportsbook.DraftKings.com")
                       and "Retail"/OTB rows with Handle and Gross Receipts
Mapping
  sb_total handle / ngr ("Taxable AGR") / tax      <- SW Tax Summary TOTAL
  osb / retail_sb handle + ggr ("Gross Receipts")  <- sum of SW Details rows
  Indiana allows no promo deduction for sports wagering and publishes none.
(file is in_.py because "in" is a Python keyword)
"""

import io
import re

from urllib.parse import urljoin

import openpyxl

from ..common import Row, fetch, num, periods

STATE = "IN"


def _url(p):
    return f"https://www.in.gov/igc/files/reports/{p[:4]}/{p}-Revenue.xlsx"


def _parse(body, p, url):
    out = []
    wb = openpyxl.load_workbook(io.BytesIO(body), data_only=True)
    def text(ws):
        return " ".join(str(c) for r in ws.iter_rows(max_row=4, values_only=True) for c in r if c).lower()
    # older files name sheets "Sheet1..8", so find them by their titles
    summ = next((ws for ws in wb.worksheets if "summary of sports wagering tax" in text(ws)), None)
    det = next((ws for ws in wb.worksheets if "detail of sports wagering tax" in text(ws)), None)
    if summ:
        hdr = None
        for r in summ.iter_rows(values_only=True):
            if r and r[0] and "sports wagering agr" in str(r[0]).lower():
                hdr = [str(x or "").strip().lower().rstrip("*").strip() for x in r]
            elif hdr and r and str(r[0]).strip().upper() == "TOTAL":
                for i, h in enumerate(hdr):
                    m = {"handle": "handle", "taxable agr": "ngr", "tax": "tax", "sports wagering tax": "tax"}.get(h)
                    if m and num(r[i]) is not None:
                        out.append(Row(STATE, p, "sb_total", m, num(r[i]), url, "TOTAL",
                                       {"handle": "Handle", "ngr": "Taxable AGR", "tax": "Sports Wagering Tax"}[m]))
                break
    if det:
        acc = {}
        for r in det.iter_rows(values_only=True):
            cells = list(r)
            for i, c in enumerate(cells):
                if not isinstance(c, str):
                    continue
                c = c.strip()
                online = re.match(r"^[A-Z]{2,3}\s*-\s*\S", c)
                retail = c.lower() == "retail" or c.startswith("WC ") or c.lower().startswith("otb")
                if not (online or retail):
                    continue
                # next two numbers to the right (blank spacer cells sit between them)
                nums = []
                for x in cells[i + 1:]:
                    if isinstance(x, str) and x.strip():
                        break
                    if num(x) is not None:
                        nums.append(num(x))
                    if len(nums) == 2:
                        break
                h = nums[0] if nums else None
                g = nums[1] if len(nums) > 1 else None
                if h is None:
                    continue
                prod = "osb" if online else "retail_sb"
                a = acc.setdefault(prod, [0.0, 0.0])
                a[0] += h
                a[1] += g or 0.0
                if online:
                    op = re.sub(r"^[A-Z]{2,3}\s*-\s*", "", c)
                    out.append(Row(STATE, p, "osb", "handle", h, url, op, "Handle"))
                    if g is not None:
                        out.append(Row(STATE, p, "osb", "ggr", g, url, op, "Gross Receipts"))
        for prod, (h, g) in acc.items():
            out.append(Row(STATE, p, prod, "handle", h, url, "TOTAL", "Handle (sum of SW Details rows)"))
            out.append(Row(STATE, p, prod, "ggr", g, url, "TOTAL", "Gross Receipts (sum of SW Details rows)"))
    return out


INDEX = "https://www.in.gov/igc/publications/monthly-revenue/"


def _links():
    """Workbook links as posted on the index page. IGC is not consistent with file names
    (Nov 2026 is "2026-11 Revenue.xlsx" with a space; others use a hyphen or a /dA/ path),
    so read the real links instead of guessing them."""
    try:
        html = fetch(INDEX, max_age_days=0.1, binary=False)
    except Exception as e:  # noqa: BLE001 - fall back to the URL pattern
        print(f"  IN: index page unavailable ({e}); guessing file names")
        return {}
    out = {}
    for href in re.findall(r'href="([^"]+?\.xlsx[^"]*)"', html, re.I):
        m = re.search(r"(20\d\d)-(\d\d)(?:-|%20|\s)Revenue\.xlsx", href, re.I)
        if m:
            out.setdefault(f"{m[1]}-{m[2]}", urljoin(INDEX, href))
    return out


def scrape():
    rows = []
    links = _links()
    for p in periods():
        url = links.get(p, _url(p))
        try:
            body = fetch(url)
        except FileNotFoundError:
            if p in links:
                raise
            continue
        if not body.startswith(b"PK"):  # an HTML "not found" page served with status 200
            if p in links:
                raise ValueError(f"IN {p}: {url} is not a workbook")
            continue
        rows += _parse(body, p, url)
    return rows
