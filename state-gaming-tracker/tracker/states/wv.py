"""West Virginia - WV Lottery. Sports wagering (online / retail split, by app
and casino) and interactive gaming (iGaming, by app and casino).

Source page: https://business.wvlottery.com/resourcesPayments  ("Other reports")
  Sports_Wagering_Monthly_Summary_by_Skin.zip   monthly, by casino + skin:
      "Tix Sold" -> handle, "Taxable Revenue" -> ggr
      (taxable receipts = tickets written - voids - tickets cashed; checked
      against the weekly summary, so it is GGR: WV deducts no promos)
      columns named "<casino> RETAIL" -> retail_sb, every other skin -> osb
  i-Gaming_Monthly_Summary_by_Skin.zip          monthly, by casino + skin:
      "Tix Sold" -> handle, "Taxable Revenue" -> ngr (the statute's adjusted
      gross interactive gaming receipts, taxed at 15%)
  Sports_Wagering.zip / i-Gaming.zip            weekly summaries (week ends Saturday)

Months not yet in the monthly files are built from the weekly summaries: each
week is spread evenly over its days (the fiscal year's first row covers only the
days from 1 July), and a month with at least 14 days covered is scaled up to the
full month at the covered days' average daily rate. Those rows are labelled
ESTIMATE and are replaced by the official figures once the monthly file has the
month. Back-testing on months that have both: the day-split weekly figure was
within ~0.5-2.6% of the official monthly online handle.

Tax: 10% of sports taxable receipts, 15% of iGaming taxable revenue (stated on
the files); recorded as DERIVED.
"""
import io
import re
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta

import openpyxl

from ..common import Row, START_PERIOD, fetch, links
from ..weekly import to_months

STATE = "WV"
PAGE = "https://business.wvlottery.com/resourcesPayments"


def _zip_url(html, name):
    u = links(html, r"/" + re.escape(name) + r"\.zip$", PAGE)
    return u[0] if u else None


def _books(url):
    z = zipfile.ZipFile(io.BytesIO(fetch(url, max_age_days=1)))
    for n in sorted(z.namelist()):
        if n.lower().endswith(".xlsx"):
            yield n, openpyxl.load_workbook(io.BytesIO(z.read(n)), data_only=True, read_only=False)


def _monthly(url, product_online, metric_rev):
    """{(period, product, operator, metric): value} from a by-skin workbook zip."""
    out = defaultdict(float)
    for name, wb in _books(url):
        ws = wb.worksheets[0]
        skins = {c.column: str(c.value).strip() for c in ws[2] if c.value}
        for row in ws.iter_rows(min_row=4):
            d = row[0].value
            if not isinstance(d, datetime):
                continue
            period = f"{d.year}-{d.month:02d}"
            if period < START_PERIOD:
                continue
            for col, skin in skins.items():
                h, g = row[col - 1].value, row[col].value
                if h is None and g is None:
                    continue
                if "RETAIL" in skin.upper():
                    prod, op = "retail_sb", skin.title()
                else:
                    prod, op = product_online, skin
                out[(period, prod, op, "handle")] += h or 0
                out[(period, prod, op, metric_rev)] += g or 0
    return out


def _casinos(url):
    """{skin name as stored: casino name ("Charles Town", ...)} from the newest by-skin workbook;
    row 1 names the casino over its skins' columns ("CHARLES TOWN (CTR)"), row 2 the skin."""
    out = {}
    for name, wb in _books(url):
        ws = wb.worksheets[0]
        casino = None
        for c1, c2 in zip(ws[1], ws[2]):
            if c1.value:
                casino = re.sub(r"\s*\(.*", "", str(c1.value)).strip().title()
            if c2.value and casino:
                skin = str(c2.value).strip()
                out[skin.title() if "RETAIL" in skin.upper() else skin] = casino
    return out


def _weekly(url, cols, sheet="Total"):
    """[(week_end date, days in row, {metric: value})] from weekly summary zip; cols = {metric: header}.
    sheet: "Total" (statewide) or a casino's sheet ("Charles Town", "Mardi Gras", ...)."""
    weeks = {}
    for name, wb in _books(url):
        if sheet in wb.sheetnames:
            ws = wb[sheet]
        elif sheet == "Total":
            ws = wb.worksheets[0]
        else:
            continue
        hdr = None
        for row in ws.iter_rows(values_only=True):
            if hdr is None:
                labels = {re.sub(r"\s+", " ", str(x)).strip(): i for i, x in enumerate(row) if x}
                if all(any(h == k or k.startswith(h) for k in labels) for h in cols.values()):
                    hdr = {m: next(i for k, i in labels.items() if k == h or k.startswith(h)) for m, h in cols.items()}
                continue
            d, days = row[0], 7
            if isinstance(d, str):
                mm = re.match(r"(\d+)/(\d+)/(\d{4})", d.strip())
                if not mm:
                    continue
                d = datetime(int(mm.group(3)), int(mm.group(1)), int(mm.group(2)))
                if "*" in row[0]:  # first row of a fiscal year: starts 1 July
                    days = (d.date() - date(d.year, 7, 1)).days + 1
            if not isinstance(d, datetime) or not isinstance(row[hdr[next(iter(cols))]], (int, float)):
                continue
            weeks[d.date()] = (days, {m: row[i] or 0 for m, i in hdr.items()})
    return [(e, dd, v) for e, (dd, v) in sorted(weeks.items())]


def _from_weeks(weeks, after, product, url, what):
    """Rows for months after `after` (not yet in the monthly files) built from weekly rows."""
    rows = []
    for p, (vals, label, _) in to_months(weeks, what, "WV Lottery weekly summaries").items():
        if p <= after or p < START_PERIOD:
            continue
        # WV publishes an official monthly by-app file later, so even a fully covered month is
        # provisional until then: label it ESTIMATE (the dashboard marks those)
        if label.startswith("DERIVED: "):
            label = "ESTIMATE: pending the official monthly report; " + label[len("DERIVED: "):]
        for m, v in vals.items():
            rows.append(Row(STATE, p, product, m, v, url, label=label))
    return rows


def scrape():
    html = fetch(PAGE, max_age_days=1, binary=False)
    rows = []
    for prod, skin_zip, week_zip, rev, rate, cols in [
        ("osb", "Sports_Wagering_Monthly_Summary_by_Skin", "Sports_Wagering", "ggr", 0.10,
         {"handle": "Mobile Gross Tickets Written", "ggr": "Mobile Taxable Receipts"}),
        ("igaming", "i-Gaming_Monthly_Summary_by_Skin", "i-Gaming", "ngr", 0.15,
         {"handle": "Wagers", "ngr": "Revenue"}),
    ]:
        url = _zip_url(html, skin_zip)
        if not url:
            raise RuntimeError(f"WV: {skin_zip}.zip not linked on {PAGE}")
        data = _monthly(url, prod, rev)
        label_rev = ("Taxable Revenue (tickets written - voids - cashed)" if rev == "ggr"
                     else "Taxable Revenue (adjusted gross interactive gaming receipts)")
        totals = defaultdict(float)
        for (p, pr, op, m), v in data.items():
            rows.append(Row(STATE, p, pr, m, round(v, 2), url, operator=op,
                            label="Tix Sold" if m == "handle" else label_rev))
            totals[(p, pr, m)] += v
        for (p, pr, m), v in totals.items():
            rows.append(Row(STATE, p, pr, m, round(v, 2), url,
                            label=("Tix Sold" if m == "handle" else label_rev) + " (sum of skins/casinos)"))
            if m == rev:
                rows.append(Row(STATE, p, pr, "tax", round(v * rate, 2), url,
                                label=f"DERIVED: {rate:.0%} privilege tax on taxable revenue"))
        last = max(p for p, pr, _ in totals if pr == prod)
        wurl = _zip_url(html, week_zip)
        if wurl:
            what = "online sports" if prod == "osb" else "iGaming"
            new = _from_weeks(_weekly(wurl, cols), last, prod, wurl, what)
            rows += new
            rows += _weekly_detail(new, data, _casinos(url), wurl, prod, rev, rate, last)
    return rows


RETAIL_COLS = {"handle": "Retail Gross Tickets Written", "ggr": "Retail Taxable Receipts"}
MOBILE_COLS = {"handle": "Mobile Gross Tickets Written", "ggr": "Mobile Taxable Receipts"}
IG_COLS = {"handle": "Wagers", "ngr": "Revenue"}


def _weekly_detail(total_rows, data, casino_of, wurl, prod, rev, rate, last):
    """For months built from weekly reports: retail by casino, apps, and tax.

    The weekly files split by casino, not by app. A casino that hosts one app gives that app
    exactly; a casino hosting several (Charles Town: DraftKings, Fanatics, theScore) is split
    across them by each app's share of that casino over the last three official months.
    Everything is labelled ESTIMATE and is replaced once the official monthly file has the month."""
    months = sorted({r.period for r in total_rows})
    if not months:
        return []
    out = []
    official = sorted({p for (p, _, _, _) in data if p <= last})[-3:]
    casinos = sorted(set(casino_of.values()))
    # tax on the statewide online total
    for r in total_rows:
        if r.metric == rev and r.operator == "TOTAL":
            out.append(Row(STATE, r.period, prod, "tax", round(r.value * rate, 2), wurl,
                           label=f"ESTIMATE: pending the official monthly report; {rate:.0%} privilege tax "
                                 "on taxable revenue from the weekly reports"))
    online_cols = MOBILE_COLS if prod == "osb" else IG_COLS
    retail = defaultdict(float)
    for casino in casinos:
        skins = [s for s, c in casino_of.items() if c == casino and "Retail" not in s
                 and any((p, prod, s, "handle") in data for p in official)]
        per = {p: v for p, (v, _, _) in to_months(_weekly(wurl, online_cols, casino), casino,
                                                  "weekly").items() if p in months}
        for p, vals in per.items():
            for m, v in vals.items():
                if not skins:
                    continue
                base = {s: sum(data.get((q, prod, s, m), 0.0) for q in official) for s in skins}
                tot = sum(base.values())
                if tot <= 0:  # e.g. a casino that lost money over the window: split by handle
                    base = {s: sum(data.get((q, prod, s, "handle"), 0.0) for q in official) for s in skins}
                    tot = sum(base.values()) or 1.0
                how = ("the only app at " + casino if len(skins) == 1 else
                       f"{casino}'s weekly total split by this app's share of {casino} in "
                       f"{official[0]} to {official[-1]}")
                for s in skins:
                    out.append(Row(STATE, p, prod, m, round(v * base[s] / tot, 2), wurl, operator=s,
                                   label=f"ESTIMATE: pending the official monthly report; weekly reports, {how}"))
        if prod == "osb":
            rs = [s for s, c in casino_of.items() if c == casino and "Retail" in s]
            for p, (vals, _, _) in to_months(_weekly(wurl, RETAIL_COLS, casino), casino, "weekly").items():
                if p not in months or not rs:
                    continue
                for m, v in vals.items():
                    out.append(Row(STATE, p, "retail_sb", m, round(v, 2), wurl, operator=rs[0],
                                   label="ESTIMATE: pending the official monthly report; retail, weekly reports"))
                    retail[(p, m)] += v
    for (p, m), v in retail.items():
        out.append(Row(STATE, p, "retail_sb", m, round(v, 2), wurl,
                       label="ESTIMATE: pending the official monthly report; retail, sum of casinos' weekly reports"))
        if m == "ggr":
            out.append(Row(STATE, p, "retail_sb", "tax", round(v * rate, 2), wurl,
                           label=f"ESTIMATE: pending the official monthly report; {rate:.0%} privilege tax"))
    return out
