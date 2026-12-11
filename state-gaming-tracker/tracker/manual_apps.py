"""Hand-entered online sports figures BY APP, for states whose regulator can't be downloaded.

Files: data/manual/apps/<st>.csv, one row per app per month, app names pre-filled:
    period,app,handle,winnings,source_url     (KY: the dashboard shows handle and winnings)
    period,app,handle,ggr,source_url          (other states)
GGR = handle - winnings where winnings are given. A month is used only when EVERY app row
for it has a handle and a GGR (or winnings); enter 0 for an app that took no bets. A
partly filled month is skipped, so a half-typed month never skews market share.
"""
import csv
import glob
import os
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(HERE, "data", "manual", "apps")

# state: (first month, second figure, apps, report)
APPS = {
    "KY": ("2024-01", "winnings", ["FanDuel", "DraftKings", "bet365", "Fanatics", "Caesars", "BetMGM",
                                   "theScore Bet (PENN)", "Circa Sports", "Prime Sports"],
           "https://public.tableau.com/app/profile/khrc.sports.wagering/viz/SportsWageringMarketReport/SWStory"),
    "AZ": ("2024-01", "ggr", ["FanDuel", "DraftKings", "BetMGM", "Caesars", "Fanatics", "bet365", "BetRivers",
                              "ESPN BET", "Hard Rock Bet", "All other apps"],
           "https://gaming.az.gov/resources/reports#current-adg-reports"),
    "KS": ("2024-01", "ggr", ["DraftKings", "FanDuel", "BetMGM", "Caesars", "Fanatics", "ESPN BET", "All other apps"],
           "https://www.kslottery.gov/publications/sports-monthly-detail-breakdown/"),
    "ME": ("2024-01", "ggr", ["DraftKings", "Caesars", "All other apps"],
           "https://www.maine.gov/dps/gcu/sports-wagering/sports-wagering-revenue"),
    "MO": ("2025-12", "ggr", ["FanDuel", "DraftKings", "BetMGM", "Caesars", "Fanatics", "bet365", "ESPN BET",
                              "All other apps"],
           "http://mgc.dps.mo.gov/SportsWagering/sw_financials/rb_SWFin_main.html"),
}


def _num(v):
    v = (v or "").strip().replace("$", "").replace(",", "").replace(" ", "")
    if v.startswith("(") and v.endswith(")"):
        v = "-" + v[1:-1]
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return "bad"


def _months(first):
    t = datetime.now(timezone.utc)
    last = f"{t.year if t.month > 1 else t.year - 1}-{(t.month - 1) or 12:02d}"
    y, m = map(int, first.split("-"))
    while f"{y}-{m:02d}" <= last:
        yield f"{y}-{m:02d}"
        m += 1
        if m > 12:
            y, m = y + 1, 1


def extend_templates():
    """Create each file if missing and add blank rows for new months (apps pre-filled)."""
    os.makedirs(DIR, exist_ok=True)
    for st, (first, second, apps, src) in APPS.items():
        p = os.path.join(DIR, st.lower() + ".csv")
        cols = ["period", "app", "handle", second, "source_url"]
        rows = []
        if os.path.exists(p):
            with open(p, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
        have = {(r["period"], r["app"]) for r in rows}
        add = [{"period": per, "app": a, "source_url": src}
               for per in _months(first) for a in apps if (per, a) not in have]
        if add or not rows:
            rows = sorted(rows + add, key=lambda r: (r["period"], apps.index(r["app"]) if r["app"] in apps else 99))
            with open(p, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
                w.writeheader()
                w.writerows(rows)


def rows():
    """Long-format rows (state, period, osb, app, handle/ggr) for every COMPLETE month."""
    out = []
    for p in sorted(glob.glob(os.path.join(DIR, "*.csv"))):
        st = os.path.basename(p)[:2].upper()
        with open(p, newline="", encoding="utf-8") as f:
            recs = list(csv.DictReader(f))
        by = {}
        for r in recs:
            by.setdefault(r["period"], []).append(r)
        for per, rs in sorted(by.items()):
            vals = []
            for r in rs:
                h = _num(r.get("handle"))
                g = _num(r.get("ggr")) if "ggr" in r else None
                w = _num(r.get("winnings")) if "winnings" in r else None
                if "bad" in (h, g, w):
                    print(f"  manual app entry skipped (not a number): {st} {per} {r.get('app')}")
                    vals = None
                    break
                if g is None and w is not None and h is not None:
                    g = h - w
                vals.append((r, h, g, w))
            if not vals or all(h is None and g is None for _, h, g, _ in vals):
                continue
            if any(h is None or g is None for _, h, g, _ in vals):
                print(f"  manual app entries for {st} {per} are incomplete - month skipped until every app is filled in")
                continue
            for r, h, g, w in vals:
                src = r.get("source_url") or ""
                how = "handle minus winnings" if w is not None else "as reported"
                out.append({"state": st, "period": per, "product": "osb", "operator": r["app"], "metric": "handle",
                            "value": h, "label": "Online handle [manual entry]", "source_url": src})
                out.append({"state": st, "period": per, "product": "osb", "operator": r["app"], "metric": "ggr",
                            "value": g, "label": f"Online GGR ({how}) [manual entry]", "source_url": src})
    return out
