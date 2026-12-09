"""New Hampshire - NH Lottery Commission. Sports betting (DraftKings monopoly:
mobile + retail sportsbooks), one unaudited summary PDF per fiscal year.

Page: https://www.nhlottery.com/About-Us/Financial-Reports  ("Sports Betting Summary FYxx")
Each PDF row: Mon-YY then Mobile (Handle, GGR, State Rev Share), Retail (same),
Combined (same). Mobile -> osb, Retail -> retail_sb; Rev Share -> tax (the
state's share of GGR under its contract with DraftKings).
DraftKings is the only operator, so operator rows are written for it too.
"""
import re
import subprocess

from ..common import Row, START_PERIOD, fetch, links, month_from_text

STATE = "NH"
PAGE = "https://www.nhlottery.com/About-Us/Financial-Reports"
NUM = r"\(?\$?\s*-?[\d,]+\)?|\s-\s"


def _text(pdf):
    return subprocess.run(["pdftotext", "-layout", "-", "-"], input=pdf, capture_output=True).stdout.decode()


def _num(s):
    s = s.strip()
    if s in ("-", ""):
        return None
    neg = s.startswith("(") or s.startswith("-")
    v = float(re.sub(r"[^\d.]", "", s))
    return -v if neg else v


def parse(text, url):
    rows = []
    for line in text.splitlines():
        m = re.match(r"\s*([A-Z][a-z]{2})-(\d{2})\s+(.*)$", line)
        if not m:
            continue
        period = month_from_text(f"{m.group(1)} 20{m.group(2)}")
        if not period or period < START_PERIOD:
            continue
        rest = re.sub(r"[A-Z][a-z]{2}-\d{2}", " | ", m.group(3))
        parts = [p for p in rest.split("|")]
        vals = []
        for p in parts[:2]:  # mobile, retail
            nums = re.findall(r"\(?\$?\s*[\d,]{2,}\)?", p)
            vals.append([_num(x) for x in nums])
        for prod, v in zip(("osb", "retail_sb"), vals):
            if len(v) < 3:
                continue
            h, g, t = v[:3]
            for metric, val, lab in (("handle", h, "Handle"), ("ggr", g, "GGR"), ("tax", t, "State Rev Share")):
                rows.append(Row(STATE, period, prod, metric, val, url, label=lab))
                if prod == "osb" and metric != "tax":
                    rows.append(Row(STATE, period, prod, metric, val, url, operator="DraftKings",
                                    label=lab + " (DraftKings is NH's only mobile operator)"))
    return rows


def scrape():
    html = fetch(PAGE, max_age_days=1, binary=False)
    urls = links(html, r"Sports[-_]Betting[-_]Summary[-_]FY\d+[^/]*\.pdf$", PAGE)
    out = {}
    for u in urls:
        fy = int(re.search(r"FY(\d+)", u).group(1))
        if 2000 + fy < int(START_PERIOD[:4]):
            continue
        newest = fy >= max(int(re.search(r"FY(\d+)", x).group(1)) for x in urls) - 1
        for r in parse(_text(fetch(u, max_age_days=1 if newest else None)), u):
            out[(r.period, r.product, r.operator, r.metric)] = r
    return list(out.values())
