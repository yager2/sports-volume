"""Illinois - Gaming Board (IGB). Sports wagering (no iGaming).

Reports come from an ASP.NET form (embedded on
https://igb.illinois.gov/sports-wagering/sports-reports.html):
  https://igbapps.illinois.gov/SportsReports_AEM.aspx
We post it once per month for two CSVs ("Completed Events", accrual basis -
the basis IGB uses for its headline numbers):
  Detail Report       - Tier 1/2 handle + payout by sport level, location type
                        (Online / In-Person) and licensee
  Tax Summary Report  - State AGR, State Tax, Cook County tax, per-wager
                        tax (from July 2025), Total Payment by licensee
Mapping
  handle = Tier 1 Handle + Tier 2 Handle (completed events)
  ggr    = handle - payouts (completed events)
  ngr    = "State AGR" (adjusted gross sports wagering receipts)
  tax    = "Total Payment" (state + Cook County + per-wager tax + expired tickets)
  promo  = not published by IGB
Operator = licensee (the casino / track holding the license, not the app brand).
"""

import csv
import io
import os
import re
import time

import requests

from ..common import CACHE_DIR, Row, UA, month_name, num, periods

STATE = "IL"
URL = "https://igbapps.illinois.gov/SportsReports_AEM.aspx"
SRC = "https://igb.illinois.gov/sports-wagering/sports-reports.html"


def _get(period: str, report: str) -> str:
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, f"il_{report.replace(' ', '')}_{period}.csv")
    recent = period >= list(periods())[-3]  # recent months may be amended
    if os.path.exists(path) and not (recent and time.time() - os.path.getmtime(path) > 86400):
        return open(path, encoding="utf-8").read()
    s = requests.Session()
    s.headers["User-Agent"] = UA
    h = s.get(URL, timeout=60).text
    form = dict(re.findall(r'name="(__[A-Z]+)" id="__[A-Z]+" value="([^"]*)"', h))
    mn, yr = month_name(period), period[:4]
    form.update({"SearchType": "TypeAccrual", "SearchCash": "Detail Report", "SearchAccrual": report,
                 "SearchStartMonth": mn, "SearchStartYear": yr, "SearchEndMonth": mn, "SearchEndYear": yr,
                 "ViewType": "ViewCSV", "ButtonSearch.x": "10", "ButtonSearch.y": "10"})
    r = s.post(URL, data=form, timeout=120)
    r.raise_for_status()
    if "text/csv" not in r.headers.get("content-type", ""):
        raise FileNotFoundError(f"IL {report} {period}: no CSV returned")
    with open(path, "w", encoding="utf-8") as f:
        f.write(r.text)
    return r.text


PROD = {"online wagering": "osb", "in-person wagering": "retail_sb"}


def scrape():
    rows = []
    for p in periods():
        try:
            det = list(csv.reader(io.StringIO(_get(p, "Detail Report"))))
            tax = list(csv.reader(io.StringIO(_get(p, "Tax Summary Report"))))
        except FileNotFoundError:
            continue
        # ---- detail: sum tiers, by product + licensee
        hdr = next((r for r in det if r and r[0] == "Sport Level"), None)
        if not hdr:
            continue
        hi = [i for i, h in enumerate(hdr) if h.endswith("Handle")]
        pi = [i for i, h in enumerate(hdr) if h.endswith("Payout")]
        acc = {}
        for r in det:
            if len(r) < len(hdr) - 1 or r[0] in ("Sport Level", "Total") or r[1] not in ("Online Wagering", "In-Person Wagering"):
                continue
            prod = PROD[r[1].lower()]
            h = sum(num(r[i]) or 0 for i in hi)
            pay = sum(num(r[i]) or 0 for i in pi)
            for op in (r[2].strip(), "TOTAL"):
                a = acc.setdefault((prod, op), [0.0, 0.0])
                a[0] += h
                a[1] += pay
        if not acc or acc.get(("osb", "TOTAL"), [0])[0] == 0:
            continue  # month not reported yet
        for (prod, op), (h, pay) in acc.items():
            rows.append(Row(STATE, p, prod, "handle", h, SRC, op, "Tier 1 + Tier 2 Handle (completed events)"))
            rows.append(Row(STATE, p, prod, "ggr", h - pay, SRC, op, "Handle - Payout (completed events)"))
        # ---- tax summary
        th = next((r for r in tax if r and r[0] == "Location Type"), None)
        if th:
            ia, it = th.index("State AGR"), th.index("Total Payment")
            tacc = {}
            for r in tax:
                if len(r) <= it or r[0].lower() not in PROD:
                    continue
                prod = PROD[r[0].lower()]
                for op in (r[1].strip(), "TOTAL"):
                    a = tacc.setdefault((prod, op), [0.0, 0.0])
                    a[0] += num(r[ia]) or 0
                    a[1] += num(r[it]) or 0
            for (prod, op), (agr, pay) in tacc.items():
                rows.append(Row(STATE, p, prod, "ngr", agr, SRC, op, "State AGR"))
                rows.append(Row(STATE, p, prod, "tax", pay, SRC, op, "Total Payment (state + Cook County + per-wager tax)"))
    return rows
