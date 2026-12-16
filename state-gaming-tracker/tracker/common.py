"""Shared model + helpers for every state module.

DATA MODEL (one row = one number published by a regulator)
-----------------------------------------------------------
state      2-letter code ("PA")
period     "YYYY-MM" calendar month (weekly states are rolled up by the module)
product    one of PRODUCTS below
operator   "TOTAL" for the statewide figure; otherwise the licensee/skin name
           exactly as the regulator prints it
metric     one of METRICS below
value      float, US dollars
source_url the exact file the number came from
label      the regulator's own wording for the line (so every normalised
           metric can be traced back to what the state actually calls it)

Every module MUST emit operator="TOTAL" rows for each (period, product,
metric) it reports. Operator rows are optional extra detail; nothing
downstream sums operator rows, so a missing operator can never distort a
state total.

METRIC DEFINITIONS (normalised across states; see SOURCES.md per state)
  handle  amount wagered. iGaming "handle" is the regulator's wagers line
          (slots handle recycles winnings, so it is much larger than OSB).
  ggr     gross gaming revenue = handle - payouts (before promo deduction).
  promo   promotional credits / free bets the state reports (wagered or
          deducted - see each state's label).
  ngr     the state's taxable / adjusted / net revenue figure, i.e. after any
          promo deduction the state allows. Where a state allows no promo
          deduction, ngr == ggr and the module says so in the label.
  tax     state tax / payment due on the month.
"""

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import date, datetime

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
STATE_DIR = os.path.join(DATA_DIR, "states")
CACHE_DIR = os.path.join(ROOT, ".cache")  # raw downloads, git-ignored

# Earliest month collected. Older history is available for most states but
# makes the first run slow; lower it and re-run to backfill further.
START_PERIOD = os.environ.get("START_PERIOD", "2024-01")

PRODUCTS = (
    "osb",          # online / mobile sports betting
    "retail_sb",    # retail sportsbook (kept where the state splits it out)
    "sb_total",     # sports betting where the state does NOT split online/retail
    "igaming",      # online casino total (slots + tables + poker/peer)
    "igaming_slots",
    "igaming_tables",
    "igaming_poker",
)
METRICS = ("handle", "ggr", "promo", "ngr", "tax")

COLUMNS = ["state", "period", "product", "operator", "metric", "value", "label", "source_url"]

# An honest client name. Several regulator sites (behind Cloudflare and
# similar) reject requests that claim to be a browser but are not one.
UA = "state-gaming-tracker/1.0"

MONTHS = {m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July",
     "August", "September", "October", "November", "December"], start=1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9


@dataclass
class Row:
    state: str
    period: str
    product: str
    metric: str
    value: float
    source_url: str
    operator: str = "TOTAL"
    label: str = ""

    def __post_init__(self):
        assert self.product in PRODUCTS, self.product
        assert self.metric in METRICS, self.metric
        assert re.fullmatch(r"\d{4}-\d{2}", self.period), self.period


# --------------------------------------------------------------------------
# HTTP with an on-disk cache
# --------------------------------------------------------------------------
_session = requests.Session()
_session.headers.update({"User-Agent": UA, "Accept": "*/*"})


def fetch(url: str, *, max_age_days: float | None = None, binary: bool = True,
          timeout: int = 90, retries: int = 3) -> bytes | str:
    """GET url, caching the body under .cache/. A cached copy younger than
    max_age_days (None = forever) is reused. Report files for closed months
    rarely change, so modules pass max_age_days only for index pages and the
    newest files."""
    # Anything that can change (index pages, the newest files) is re-downloaded after 30 minutes
    # at most: runs are hourly, and a longer cache made new reports show up hours late
    # (Michigan, Dec 2026). Closed months (max_age_days=None) stay cached for good.
    if max_age_days is not None:
        max_age_days = min(max_age_days, 0.02)
    os.makedirs(CACHE_DIR, exist_ok=True)
    key = hashlib.sha1(url.encode()).hexdigest()
    ext = os.path.splitext(url.split("?")[0])[1][:6]
    path = os.path.join(CACHE_DIR, key + ext)
    if os.path.exists(path):
        age = (time.time() - os.path.getmtime(path)) / 86400
        if max_age_days is None or age < max_age_days:
            with open(path, "rb") as f:
                body = f.read()
            return body if binary else body.decode("utf-8", "replace")
    last = None
    for i in range(retries):
        try:
            r = _session.get(url, timeout=timeout)
            if r.status_code == 404:
                raise FileNotFoundError(url)
            r.raise_for_status()
            with open(path, "wb") as f:
                f.write(r.content)
            return r.content if binary else r.text
        except FileNotFoundError:
            raise
        except Exception as e:  # network hiccup - back off and retry
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def exists(url: str) -> bool:
    try:
        fetch(url, max_age_days=30)
        return True
    except (FileNotFoundError, RuntimeError):
        return False


# --------------------------------------------------------------------------
# Parsing helpers
# --------------------------------------------------------------------------
def num(x) -> float | None:
    """'$1,234.50' -> 1234.5 ; '(1,234)' -> -1234 ; '-' / '' -> None."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    s = str(x).strip().replace("$", "").replace(",", "").replace(" ", "")
    if s in ("", "-", "--", "—", "N/A", "n/a", "NA", "*"):
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    if s.endswith("%"):
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def ym(year: int, month: int) -> str:
    return f"{int(year):04d}-{int(month):02d}"


def month_from_text(text: str) -> str | None:
    """'October 2026' / 'Oct-26' / '10/31/2026' -> '2026-10'."""
    t = str(text).strip()
    m = re.search(r"(\d{1,2})/\d{1,2}/(\d{4})", t)
    if m:
        return ym(m.group(2), m.group(1))
    m = re.search(r"([A-Za-z]{3,9})\.?[\s\-_,]*'?(\d{4}|\d{2})\b", t)
    if m and m.group(1).lower() in MONTHS:
        y = int(m.group(2))
        y = y + 2000 if y < 100 else y
        return ym(y, MONTHS[m.group(1).lower()])
    m = re.search(r"(\d{4})-(\d{2})", t)
    if m:
        return ym(m.group(1), m.group(2))
    return None


def periods(start: str = None, end: str | None = None):
    """Yield 'YYYY-MM' from start through end (default: last month)."""
    start = start or START_PERIOD
    if end is None:
        t = date.today()
        end = ym(t.year - (t.month == 1), 12 if t.month == 1 else t.month - 1)
    y, m = map(int, start.split("-"))
    ey, em = map(int, end.split("-"))
    while (y, m) <= (ey, em):
        yield ym(y, m)
        m += 1
        if m == 13:
            y, m = y + 1, 1


def month_name(period: str) -> str:
    return datetime.strptime(period, "%Y-%m").strftime("%B")


def pdf_text(body: bytes, layout: bool = True) -> str:
    """Text of a PDF via poppler's pdftotext (keeps column alignment)."""
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(body)
        p = f.name
    try:
        args = ["pdftotext"] + (["-layout"] if layout else []) + [p, "-"]
        return subprocess.run(args, capture_output=True, check=True).stdout.decode("utf-8", "replace")
    finally:
        os.unlink(p)


NUM_RE = r"\(?-?\$?\s?[\d,]+(?:\.\d+)?\)?"


def numbers_in(line: str) -> list[float]:
    out = []
    for tok in re.findall(NUM_RE, line):
        v = num(tok)
        if v is not None:
            out.append(v)
    return out


def links(html: str, pattern: str, base: str) -> list[str]:
    """Absolute hrefs in html whose URL matches regex pattern (case-insens)."""
    from html import unescape
    from urllib.parse import urljoin
    seen, out = set(), []
    for h in re.findall(r'href\s*=\s*["\']([^"\']+)["\']', html, re.I):
        h = unescape(h).strip()
        if re.search(pattern, h, re.I):
            u = urljoin(base, h).replace(" ", "%20")
            if u not in seen:
                seen.add(u)
                out.append(u)
    return out


# --------------------------------------------------------------------------
# Per-state CSV store (merge so history survives source-page churn)
# --------------------------------------------------------------------------
def state_csv(state: str) -> str:
    return os.path.join(STATE_DIR, f"{state.lower()}.csv")


def load_state(state: str) -> list[dict]:
    p = state_csv(state)
    if not os.path.exists(p):
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_state(state: str, rows: list[Row]) -> int:
    """Merge new rows over the stored ones (new wins on the same key) and
    rewrite data/states/<st>.csv sorted. Returns the number of rows stored."""
    os.makedirs(STATE_DIR, exist_ok=True)
    key = lambda d: (d["period"], d["product"], d["operator"], d["metric"])
    merged = {key(d): d for d in load_state(state)}
    for r in rows:
        if r.value is None:
            continue
        d = {k: v for k, v in asdict(r).items()}
        d["value"] = round(float(r.value), 2)
        merged[key(d)] = d
    out = sorted(merged.values(), key=lambda d: (d["period"], d["product"], d["operator"] != "TOTAL", d["operator"], d["metric"]))
    with open(state_csv(state), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for d in out:
            w.writerow({c: d.get(c, "") for c in COLUMNS})
    return len(out)


def add_total(rows: list[Row], state: str, period: str, product: str, metric: str,
              value, url: str, label: str = "", operator: str = "TOTAL"):
    v = num(value) if not isinstance(value, float) else value
    if v is None:
        return
    rows.append(Row(state, period, product, metric, v, url, operator, label))


def sum_operators(rows: list[Row], *, products=None, metrics=None, label_suffix=" (sum of licensees)") -> list[Row]:
    """Build TOTAL rows by summing operator rows, for states that publish only
    per-licensee figures. Skips any (period,product,metric) that already has
    a TOTAL row."""
    have = {(r.period, r.product, r.metric) for r in rows if r.operator == "TOTAL"}
    acc: dict[tuple, list] = {}
    for r in rows:
        if r.operator == "TOTAL":
            continue
        if products and r.product not in products:
            continue
        if metrics and r.metric not in metrics:
            continue
        k = (r.period, r.product, r.metric)
        if k in have:
            continue
        a = acc.setdefault(k, [0.0, r.source_url, r.label, r.state])
        a[0] += r.value
    return [Row(st, p, prod, met, v, url, "TOTAL", lab + label_suffix)
            for (p, prod, met), (v, url, lab, st) in acc.items()]
