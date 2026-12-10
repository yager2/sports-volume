"""Nevada - Gaming Control Board (NGCB), monthly Gaming Revenue Report (PDF).

Index: https://www.gaming.nv.gov/about-us/gaming-revenue-information-gri/
  2024 - mid 2025: .../siteassets/content/about/gaming-revenue/2024Jan-gri.pdf
  since mid 2025:  .../monthly-revenue-report----october-2026.pdf (several spellings)

The first table, "Statewide - All Nonrestricted Locations", current-month columns:
  "Sports Pool (2)"      -> all sports wagering (retail + mobile): Win Amount ($000), Win Percent
  "*** Sports - Mobile"  -> wagering from personal devices (phones, computers, tablets),
                            shown as a total for all sports; it is PART of Sports Pool
                            (the by-sport rows add up to the Sports Pool total).
Mapping
  osb       ggr = Sports - Mobile win              handle = win / win percent (derived)
  retail_sb ggr = Sports Pool win - Mobile win     handle = Sports Pool handle - Mobile handle
Nevada publishes win (GGR) and win percent, not handle; handle is derived from the
win percent, which is rounded to two decimals (about +/-0.1% error on handle).
Win amounts are in thousands of dollars.
"""
import re

from ..common import Row, START_PERIOD, fetch, links, month_from_text, numbers_in, pdf_text

STATE = "NV"
INDEX = "https://www.gaming.nv.gov/about-us/gaming-revenue-information-gri/"
BASE = "https://www.gaming.nv.gov"
ASSETS = BASE + "/siteassets/content/about/gaming-revenue/"
MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def _period_of(url):
    f = url.rsplit("/", 1)[-1].lower()
    m = re.match(r"(20\d\d)([a-z]{3})-gri\.pdf$", f)
    if m and m.group(2) in MON:
        return f"{m.group(1)}-{MON.index(m.group(2)) + 1:02d}"
    return month_from_text(re.sub(r"[-_]+", " ", f.replace(".pdf", "")))


def _row(lines, label):
    for ln in lines:
        if label in ln:
            return numbers_in(ln.split(label, 1)[1])
    return None


def parse(text, url, period_hint=None):
    # The statewide table comes first. Some 2025 files have the title as an image, so when
    # the heading is missing, read the first table and take the month from the file name.
    i = text.find("Statewide - All Nonrestricted Locations")
    block = text[max(i, 0):max(i, 0) + 12000]
    m = re.search(r"Current Month\s*-\s*([A-Za-z]+)\s*-\s*(\d{4})", block)
    period = month_from_text(f"{m.group(1)} {m.group(2)}") if m else period_hint
    if period_hint and period != period_hint:
        raise ValueError(f"NV: file name says {period_hint}, report says {period} ({url})")
    lines = block.splitlines()
    pool = _row(lines, "Sports Pool (2)")     # loc, units, win, %chg, win%, ...
    mob = _row(lines, "Sports - Mobile")      # loc, win, %chg, win%, ...
    if not (period and pool and mob and len(pool) >= 5 and len(mob) >= 4):
        raise ValueError(f"NV: sports rows not found in {url}")
    pw, pp = pool[2] * 1000, pool[4] / 100
    mw, mp = mob[1] * 1000, mob[3] / 100
    if not (0 < pp < 0.5 and 0 < mp < 0.5 and 0 < mw <= pw * 1.001):
        raise ValueError(f"NV: implausible sports figures in {url}: {pool[:5]} {mob[:4]}")
    ph, mh = pw / pp, mw / mp
    src = "NGCB Gaming Revenue Report, Statewide - All Nonrestricted Locations, current month"
    return [
        Row(STATE, period, "osb", "ggr", mw, url, "TOTAL", f"Sports - Mobile: Win Amount ({src})"),
        Row(STATE, period, "osb", "handle", mh, url, "TOTAL",
            f"DERIVED: Sports - Mobile win / win percent ({mob[3]:.2f}%); Nevada publishes win, not handle"),
        Row(STATE, period, "retail_sb", "ggr", pw - mw, url, "TOTAL",
            f"Sports Pool win minus Sports - Mobile win ({src})"),
        Row(STATE, period, "retail_sb", "handle", ph - mh, url, "TOTAL",
            f"DERIVED: Sports Pool win / win percent ({pool[4]:.2f}%) minus mobile handle; Nevada publishes win, not handle"),
    ]


def scrape():
    html = fetch(INDEX, max_age_days=0.5, binary=False)
    rows, seen = [], set()
    for u in links(html, r"(gri|monthly-revenue-report)[^/]*\.pdf$", BASE):
        p = _period_of(u)
        if not p or p < START_PERIOD or p in seen:
            continue
        if "/uploadedFiles/" in u:   # old links now serve empty files; same name lives under siteassets
            u = ASSETS + u.rsplit("/", 1)[-1]
        try:
            r = parse(pdf_text(fetch(u, max_age_days=None if p < "2026-01" else 3)), u, p)
        except Exception as e:
            print(f"  NV {p}: {e}")
            continue
        seen.add(p)
        rows += r
    return rows
