"""Kansas - Kansas Lottery, "Sports Wagering Monthly Detail" PDF.

The Lottery's site refuses automated downloads (firewall), so the official PDF is saved by hand:
  1. open https://www.kslottery.gov/publications/sports-monthly-detail-breakdown/ in a browser,
  2. download the month's "Sports Wagering Monthly Detail" PDF,
  3. on GitHub, upload it to state-gaming-tracker/data/manual/pdfs/ks/ (any file name) and commit.
Every PDF in that folder is read on each run.

Page 1 ("Sports Wagering Revenues, <Month YYYY>"), one row per casino + provider, retail block then
online block, each with a subtotal:
  Settled Wagers -> handle
  Settled Wagers - Prizes -> ggr (gross revenue before promos and excise tax)
  Promotional Deductions -> promo
  Net Revenues -> ngr (after promos, federal excise tax and loss carryovers; what is taxed)
  State Share -> tax
Some cells are blank rather than "-", so numbers are placed in columns by their right edge,
lined up against the "Totals" row, which has every column filled.

Months without a PDF fall back to Covers.com's revenue tracker (labelled SECONDARY; see
tracker/secondary.py).
"""
import glob
import os
import re

from ..common import Row, month_from_text, num, pdf_text
from ..secondary import rows_for

STATE = "KS"
PAGE = "https://www.kslottery.gov/publications/sports-monthly-detail-breakdown/"
PDF_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "manual", "pdfs", "ks")
COLS = ["settled", "prizes", "promo", "excise", "carry_in", "net", "carry_out", "share"]
APPS = {"draftkings": "DraftKings", "fanduel": "FanDuel", "bet365": "bet365", "thescore": "theScore Bet",
        "espn": "ESPN BET", "betmgm": "BetMGM", "caesar": "Caesars", "fanatics": "Fanatics",
        "betrivers": "BetRivers", "hard rock": "Hard Rock Bet"}
TOKEN = re.compile(r"\(?-?[\d,]+(?:\.\d+)?\)?|(?<!\S)-(?!\S)")


def _tokens(line):
    """[(right edge, value)] for every number or lone '-' (zero) on a line."""
    out = []
    for m in TOKEN.finditer(line):
        t = m.group(0)
        out.append((m.end(), 0.0 if t == "-" else num(t)))
    return out


def _app(name):
    k = name.lower().replace("'", "")
    return next((v for key, v in APPS.items() if key in k), name.strip())


def parse(text, src):
    first = text.split("Fiscal Year through")[0]           # page 1 = the month itself
    m = re.search(r"Sports Wagering Revenues\s+([A-Za-z]+ \d{4})", first)
    period = month_from_text(m.group(1)) if m else None
    if not period:
        raise ValueError(f"KS: no month found in {src}")
    lines = first.splitlines()
    tot = next((l for l in lines if l.strip().startswith("Totals")), None)
    if not tot or len(_tokens(tot)) != len(COLS):
        raise ValueError(f"KS: Totals row not as expected in {src}")
    edges = [e for e, _ in _tokens(tot)]

    def cells(line):
        row = {}
        for e, v in _tokens(line):
            i = min(range(len(edges)), key=lambda k: abs(edges[k] - e))
            row[COLS[i]] = v
        return row

    out, block, check = [], [], {}
    for line in lines:
        s = line.strip()
        if s.startswith("Subtotal - Retail") or s.startswith("Subtotal - Online"):
            prod = "retail_sb" if "Retail" in s else "osb"
            check[prod] = cells(line)
            for name, c in block:
                out += _rows(period, prod, _app(name), c, src)
            block = []
        elif s.startswith("Totals"):
            break
        elif re.match(r"^\S.*?\s{2,}[\d(]", line) and len(_tokens(line)) >= 4 and not s.startswith("Subtotal"):
            # "Boot Hill    DraftKings   106,829,170 ..." -> provider = text before the first number
            label = re.split(r"\s{2,}\(?[\d]", line.strip(), maxsplit=1)[0]
            parts = re.split(r"\s{2,}", label)
            prov = parts[-1] if len(parts) > 1 else re.sub(r"^(Boot Hill|Kansas Star|Hollywood|KS Crossing)\s*", "", label)
            block.append((prov, cells(line)))
    # each block must add up to the report's own subtotal
    for prod, c in check.items():
        mine = sum(r.value for r in out if r.product == prod and r.metric == "handle")
        if abs(mine - c["settled"]) > 2:
            raise ValueError(f"KS {period} {prod}: apps sum to {mine:,.0f}, subtotal says {c['settled']:,.0f}")
        out += _rows(period, prod, "TOTAL", c, src)
    return out


def _rows(period, prod, op, c, src):
    settled, prizes = c.get("settled", 0.0), c.get("prizes", 0.0)
    rows = [Row(STATE, period, prod, "handle", settled, src, op, "Settled Wagers"),
            Row(STATE, period, prod, "ggr", round(settled + prizes, 2), src, op,
                "Settled Wagers minus Prizes (before promos and excise tax)"),
            Row(STATE, period, prod, "promo", 0.0 - c.get("promo", 0.0), src, op, "Promotional Deductions"),
            Row(STATE, period, prod, "ngr", c.get("net", 0.0), src, op,
                "Net Revenues (after promos, federal excise tax and loss carryovers)")]
    if op == "TOTAL":
        rows.append(Row(STATE, period, prod, "tax", c.get("share", 0.0), src, op, "State Share"))
    return rows


def scrape():
    rows, have = [], set()
    for p in sorted(glob.glob(os.path.join(PDF_DIR, "*.[pP][dD][fF]"))):
        with open(p, "rb") as f:
            r = parse(pdf_text(f.read()), PAGE)
        rows += r
        have |= {x.period for x in r}
    # Covers for the months without an official PDF
    rows += [r for r in rows_for(STATE, "Kansas", "Kansas Lottery") if r.period not in have]
    return rows
