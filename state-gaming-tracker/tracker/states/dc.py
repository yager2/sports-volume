"""District of Columbia - Office of Lottery and Gaming (OLG). Sports wagering
by licensee, one web page per month ("<Month> <Year> - (Unaudited)").

Listing: https://dclottery.com/olg/financials  (?page=N for older months)
Each licensee block: name, location, then "<Month> <Year> Totals" with
  Total Wagers (count), Handle, Prizes and Payouts, GGR, Tax Revenue, Hold %.
Classes:
  Class C = citywide mobile app / online platform        -> osb
  Class A = stadium/arena sportsbooks (Caesars at Capital One Arena, BetMGM
            at Nationals Park, FanDuel at Audi Field); their apps also take bets
            inside a zone around the venue                -> retail_sb
  Class B = other retail sportsbooks                      -> retail_sb
  The lottery's own app (GambetDC, until 2024)            -> osb
sb_total = every licensee. "Corrected" pages replace the original month.
"""
import re
from html import unescape

from ..common import Row, START_PERIOD, fetch, month_from_text

STATE = "DC"
BASE = "https://dclottery.com"
LIST = BASE + "/olg/financials?page={}"


def _lines(html):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", html, flags=re.S)
    t = unescape(re.sub(r"<[^>]+>", "\n", t))
    return [l.strip() for l in t.splitlines() if l.strip()]


def _money(s):
    s = s.replace("$", "").replace(",", "").strip()
    neg = s.startswith("(") or s.startswith("-")
    v = float(s.strip("()-"))
    return -v if neg else v


def parse(html, period, url):
    L = _lines(html)
    rows, klass = [], None
    mon = re.compile(r"^[A-Z][a-z]+ \d{4} Totals$")
    for i, l in enumerate(L):
        m = re.match(r"^Class ([A-Z])\b", l)
        if m:
            klass = m.group(1)
            continue
        if not mon.match(l) or klass is None:
            continue
        name = L[i - 2]
        if mon.match(name) or "Totals" in name:      # not the start of a licensee block
            continue
        vals = L[i + 1:i + 7]
        try:
            handle, payouts, ggr, tax = (_money(v) for v in vals[1:5])
        except ValueError:
            continue
        online = klass == "C" or re.search(r"lottery|gambet", name, re.I)
        prod = "osb" if online else "retail_sb"
        lab = f"Class {klass} licensee"
        for metric, v, what in (("handle", handle, "Handle"), ("ggr", ggr, "Gross Gaming Revenue (GGR)"),
                                ("tax", tax, "Tax Revenue")):
            rows.append(Row(STATE, period, prod, metric, v, url, operator=name, label=f"{what} ({lab})"))
    out = list(rows)
    for prod in ("osb", "retail_sb", "sb_total"):
        for metric in ("handle", "ggr", "tax"):
            vals = [r.value for r in rows if r.metric == metric and (prod == "sb_total" or r.product == prod)]
            if vals:
                what = {"osb": "Class C mobile licensees", "retail_sb": "Class A/B venue licensees",
                        "sb_total": "all licensees"}[prod]
                out.append(Row(STATE, period, prod, metric, round(sum(vals), 2), url,
                               label=f"{metric.upper() if metric == 'ggr' else metric.title()} (sum of {what})"))
    return out


def scrape():
    pages = {}
    for n in range(0, 12):
        html = fetch(LIST.format(n), max_age_days=1 if n < 2 else 7, binary=False)
        found = re.findall(r'href="(/olg/financials/([a-z]+)-(\d{4})-unaudited[^"?]*)"', html)
        if not found:
            break
        for href, mon, yr in found:
            p = month_from_text(f"{mon} {yr}")
            if p:
                # prefer a "corrected" page over the original
                if p not in pages or "corrected" in href:
                    pages[p] = BASE + href
        if min(month_from_text(f"{m} {y}") or "9999" for _, m, y in found) < START_PERIOD:
            break
    newest = max(pages) if pages else ""
    rows = []
    for p, url in sorted(pages.items()):
        if p < START_PERIOD:
            continue
        html = fetch(url, max_age_days=1 if p >= newest[:4] else None, binary=False)
        rows += parse(html, p, url)
    return rows
