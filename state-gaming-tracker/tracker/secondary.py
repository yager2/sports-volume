"""Secondary source for states whose regulator sites refuse automated downloads.

Covers.com publishes a monthly handle / gross revenue table for every state, compiled
from the regulators' reports:
  https://www.covers.com/betting/betting-revenue-tracker   (robots.txt allows it)
Its figures are online + retail COMBINED. Checked against the official figures this
tracker downloads (Oct 2025 - Sep 2026, 17 states): median gap within about +/-5%, exact
for MI, OR and WY; GGR definitions differ by state (e.g. before or after promos).
Every row is labelled "SECONDARY:" so the workbook and dashboard can flag it.
"""
import html
import re

from .common import Row, START_PERIOD, fetch

URL = "https://www.covers.com/betting/betting-revenue-tracker"
MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
                                   "sep", "oct", "nov", "dec"], 1)}
_cache = {}


def _num(v):
    if not re.search(r"\d", v):
        return None
    v = v.replace("(", "-")
    return float(re.sub(r"[^\d.\-]", "", v))


def tables():
    """{state name: {period: (handle, gross revenue)}} from the Covers page."""
    if "t" in _cache:
        return _cache["t"]
    s = fetch(URL, max_age_days=1, binary=False)
    out = {}
    for m in re.finditer(r"<h[1-4][^>]*>(.*?)</h[1-4]>\s*(?:(?!<h[1-4]).)*?(<table.*?</table>)", s, re.S):
        h = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        mm = re.match(r"(.+?) (\d{4}) monthly data$", h)
        if not mm:
            continue
        name, y = mm.group(1), int(mm.group(2))
        for r in re.findall(r"<tr.*?</tr>", m.group(2), re.S)[1:]:
            c = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip()
                 for x in re.findall(r"<t[hd][^>]*>.*?</t[hd]>", r, re.S)]
            if len(c) < 3 or c[0][:3].lower() not in MON:
                continue
            out.setdefault(name, {})[f"{y}-{MON[c[0][:3].lower()]:02d}"] = (_num(c[1]), _num(c[2]))
    _cache["t"] = out
    return out


# Covers changed method in September 2025: up to August 2025 its state figures are online +
# retail combined, from September 2025 online only. Checked against states this tracker
# downloads directly (IA, IN, LA, NH, PA, RI, WV): every one switches at 2025-09; Kentucky's
# Aug 2025 article gives total handle $193.1M (= Covers), and Oct 2026 Covers handle equals
# the KHRGC dashboard's online total.
ONLINE_FROM = "2025-09"


def rows_for(state, name, regulator):
    """Statewide handle + ggr rows for one state, labelled SECONDARY: product sb_total
    (online + retail) before ONLINE_FROM, osb (online only) from then on."""
    data = tables().get(name)
    if not data:
        raise RuntimeError(f"{name} not found on {URL}")
    rows = []
    for p, (h, g) in sorted(data.items()):
        if p < START_PERIOD:
            continue
        online = p >= ONLINE_FROM
        product = "osb" if online else "sb_total"
        scope = ("online only (Covers reports online only from September 2025)" if online
                 else "online + retail combined (Covers' method until August 2025)")
        for metric, v in (("handle", h), ("ggr", g)):
            if v is not None:
                rows.append(Row(state, p, product, metric, v, URL,
                                label=f"SECONDARY: Covers.com betting revenue tracker, compiled from {regulator} "
                                      f"reports; {scope}. The regulator does not offer automated downloads."))
    return rows


def fallback(state, name, regulator, primary, metrics=("handle", "ggr"), note=""):
    """Regulator first; Covers only when the regulator's site fails.

    For states whose regulator data (with operator splits) is already stored: run the
    regulator scraper; if it raises, return Covers rows for the months AFTER the latest
    stored regulator month only, as product "osb" (Covers' figures for these states are
    online-only). A regulator figure for the same month later overwrites the Covers one,
    because it has the same key."""
    from .common import load_state
    try:
        return primary()
    except Exception as e:  # site down / blocked
        err = f"{type(e).__name__}: {e}"
    have = [d["period"] for d in load_state(state)
            if d["product"] == "osb" and d["operator"] == "TOTAL" and d["metric"] == "handle"
            and not (d.get("label") or "").startswith("SECONDARY")]
    last = max(have) if have else START_PERIOD
    data = tables().get(name) or {}
    rows = []
    for p, (h, g) in sorted(data.items()):
        if p <= last:
            continue
        for metric, v in (("handle", h), ("ggr", g)):
            if metric in metrics and v is not None:
                rows.append(Row(state, p, "osb", metric, v, URL,
                                label=f"SECONDARY: Covers.com betting revenue tracker, compiled from {regulator} reports "
                                      f"(online). Used because the regulator's site failed this run ({err[:120]}); "
                                      f"replaced by the regulator's own figure once it can be fetched.{note}"))
    if not rows:
        print(f"  {state}: regulator failed ({err[:100]}); Covers has nothing newer than {last}")
    return rows
