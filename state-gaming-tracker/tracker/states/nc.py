"""North Carolina - State Lottery Commission (NCSLC). Online sports only
(launched 11 Mar 2024). One "Sports Betting Revenue Report" PDF per fiscal
year (July-June), re-posted each month with the new month added.

Files are found through the site's WordPress media API (the old reports page
now redirects to an image):
  https://ncgaming.gov/wp-json/wp/v2/media?search=report
Row: Month | Paid Wagering Revenue | Promo Wagering Revenue | Total Wagering
     Revenue | Cancelled/Void | Amounts Paid as Winnings | Gross Wagering
     Revenue | Estimated Tax Proceeds (newer files only)
Total wagering -> handle, promo wagering -> promo, gross wagering -> ggr,
estimated tax proceeds -> tax. Statewide only: no operator split.
"""
import json
import re

from ..common import MONTHS, Row, START_PERIOD, fetch, pdf_text

STATE = "NC"
API = ("https://ncgaming.gov/wp-json/wp/v2/media?search=report&per_page=100&page={p}"
       "&_fields=source_url,date")
FILE = re.compile(r"(Monthly.?(Revenue.?)?Report|Sports-Betting-Revenue-Report)[^/]*\.pdf$", re.I)
NUM = r"\(?-?\$\d{1,3}(?:,\d{3})*\)?"  # footnote digits are glued onto some figures


def _num(s):
    v = float(re.sub(r"[^\d.]", "", s))
    return -v if s.startswith("(") or "-" in s else v


def parse(text, url):
    m = re.search(r"FY\s*(\d{4})", text)
    if not m:
        return []
    fy = int(m.group(1))
    rows = []
    for ln in text.splitlines():
        mm = re.match(r"\s*([A-Z][a-z]+)\d*\**\s+(\$.*)$", ln)
        if not mm or mm.group(1).lower()[:3] not in MONTHS:
            continue
        mo = MONTHS[mm.group(1).lower()[:3]]
        vals = [_num(x) for x in re.findall(NUM, mm.group(2))]
        if len(vals) < 6:
            continue
        period = f"{fy - 1 if mo >= 7 else fy}-{mo:02d}"
        if period < START_PERIOD:
            continue
        paid, promo, total, void, won, gross = vals[:6]
        tax = vals[6] if len(vals) > 6 else None
        for metric, v, lab in (("handle", total, "Total Wagering Revenue (paid + promo wagers)"),
                               ("promo", promo, "Promo Wagering Revenue"),
                               ("ggr", gross, "Gross Wagering Revenue"),
                               ("tax", tax, "Estimated Tax Proceeds")):
            if v is not None:
                rows.append(Row(STATE, period, "osb", metric, v, url, label=lab))
    return rows


def scrape():
    files = []
    for page in range(1, 6):
        try:
            d = json.loads(fetch(API.format(p=page), max_age_days=1, binary=False))
        except Exception:
            break
        if not isinstance(d, list) or not d:
            break
        files += [(x["date"], x["source_url"]) for x in d if FILE.search(x["source_url"])]
        if len(d) < 100:
            break
    out = {}
    newest = max(f[0] for f in files)[:7] if files else ""
    for date, u in sorted(files):  # oldest first: a re-posted / corrected file wins
        for r in parse(pdf_text(fetch(u, max_age_days=1 if date[:7] >= newest else None)), u):
            out[(r.period, r.product, r.operator, r.metric)] = r
    return list(out.values())
