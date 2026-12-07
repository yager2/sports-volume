"""
Kalshi OPEN MARKETS by category - a point-in-time snapshot, appended daily.

Source (public, no key needed), Kalshi Trade API v2:
  GET /events?status=open&with_nested_markets=true   (paginated, cursor)
      -> every open event, its `category`, and its nested markets.
      Docs: https://docs.kalshi.com/api-reference/events/get-events
  GET /markets?status=open&mve_filter=only            (paginated, cursor)
      -> multivariate (combo / parlay) markets, which /events does NOT return.
      Docs: https://docs.kalshi.com/api-reference/market/get-markets

Category = the event's own `category` field as Kalshi labels it (the same
labels as the category tabs on kalshi.com). Combos have no single category,
so they get their own "Combos (multivariate)" row.

Output: kalshi_open_markets_by_category.csv
  snapshot_utc, category, open_events, open_markets, open_interest, volume_24h
  (one block of rows per run; re-running the same UTC day replaces that day)

Usage:
    python kalshi_open_markets.py
    python kalshi_open_markets.py --combos   # also count combo/parlay markets
                                             # (1.25M+ open on 2026-12-07: ~20+ min,
                                             #  hits the public rate limit)
"""

import collections
import csv
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = "https://api.elections.kalshi.com/trade-api/v2"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT_CSV = os.path.join(HERE, "kalshi_open_markets_by_category.csv")
FIELDS = ["snapshot_utc", "category", "open_events", "open_markets",
          "open_interest", "volume_24h"]
COMBO = "Combos (multivariate)"
DELAY = 0.12  # ~8 req/s, under the public (Basic tier) read limit


def get(path, params):
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    for attempt in range(10):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                time.sleep(DELAY)
                return json.load(r)
        except Exception as e:  # 429 / transient network
            wait = min(2 ** attempt, 60)
            print(f"  retry {attempt + 1} in {wait}s: {e}", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError(f"giving up on {url}")


def paginate(path, params, key):
    cursor = ""
    while True:
        p = dict(params, **({"cursor": cursor} if cursor else {}))
        d = get(path, p)
        yield from d.get(key) or []
        cursor = d.get("cursor") or ""
        if not cursor:
            return


def num(x):
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def is_open(m):
    return m.get("status") in ("active", "open")


def snapshot(include_combos=True):
    agg = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])  # ev, mk, oi, v24
    n = 0
    for ev in paginate("/events", {"status": "open", "limit": 200,
                                   "with_nested_markets": "true"}, "events"):
        mks = [m for m in ev.get("markets") or [] if is_open(m)]
        if not mks:
            continue
        a = agg[ev.get("category") or "Uncategorized"]
        a[0] += 1
        a[1] += len(mks)
        a[2] += sum(num(m.get("open_interest_fp")) for m in mks)
        a[3] += sum(num(m.get("volume_24h_fp")) for m in mks)
        n += 1
        if n % 2000 == 0:
            print(f"  {n} events...", file=sys.stderr)
    if include_combos:
        events = set()
        a = agg[COMBO]
        for i, m in enumerate(paginate("/markets", {"status": "open", "limit": 1000,
                                                    "mve_filter": "only"}, "markets")):
            if not is_open(m):
                continue
            events.add(m.get("event_ticker"))
            a[1] += 1
            a[2] += num(m.get("open_interest_fp"))
            a[3] += num(m.get("volume_24h_fp"))
            if i and i % 50000 == 0:
                print(f"  {i} combo markets...", file=sys.stderr)
        a[0] = len(events)
    return agg


def main():
    include_combos = "--combos" in sys.argv
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y-%m-%dT%H:%MZ")
    agg = snapshot(include_combos)

    rows = [{"snapshot_utc": stamp, "category": c, "open_events": v[0],
             "open_markets": v[1], "open_interest": round(v[2]),
             "volume_24h": round(v[3])}
            for c, v in sorted(agg.items(), key=lambda kv: -kv[1][1])]

    old = []
    if os.path.exists(OUT_CSV):
        with open(OUT_CSV, newline="") as f:
            old = [r for r in csv.DictReader(f)
                   if not r["snapshot_utc"].startswith(now.strftime("%Y-%m-%d"))]
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(old + rows)

    tot_m = sum(r["open_markets"] for r in rows)
    print(f"\nKalshi open markets, {stamp}")
    print(f"{'category':28} {'events':>8} {'markets':>9} {'share':>6}")
    for r in rows:
        print(f"{r['category']:28} {r['open_events']:>8,} {r['open_markets']:>9,} "
              f"{r['open_markets'] / tot_m:>6.1%}")
    print(f"{'TOTAL':28} {sum(r['open_events'] for r in rows):>8,} {tot_m:>9,}")


if __name__ == "__main__":
    main()
