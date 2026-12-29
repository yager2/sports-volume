"""Hourly refresh of the US revenue model (run by the state-gaming workflow after run.py).

1. panel.py on the tracker's live data (state-gaming-tracker/site/data.json, which starts at
   START_PERIOD, 2024-01). Months before that are kept from the committed history in
   data/state_implied*.csv (built once from a 2022+ backfill).
2. model.py: backtest and the current-quarter estimate (uses kalshi_hold_monthly.csv).
3. latam/: soccer-luck months for this season and the RSI Latin America estimate.
4. build_page.py: the passcode page (needs the NY_DASH_PASSWORD secret; skipped without it).
"""
import csv
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
LIVE = os.path.join(HERE, "..", "state-gaming-tracker", "site", "data.json")
sys.path.insert(0, HERE)


def read(path):
    with open(path, newline="") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def write(path, fields, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    import panel
    first = json.load(open(LIVE))["months"][0]
    first_q = f"{first[:4]}Q{(int(first[5:]) - 1) // 3 + 1}"
    keep = {}
    for name, col, cut in (("state_implied_monthly.csv", "month", first), ("state_implied.csv", "quarter", first_q)):
        _, rows = read(os.path.join(DATA, name))
        keep[name] = [r for r in rows if r[col] < cut]
    tmp = tempfile.mkdtemp()
    try:   # panel writes into data/; back the files up in case it fails half way
        for name in keep:
            shutil.copy(os.path.join(DATA, name), tmp)
        panel.build(LIVE)
        for name, col, cut in (("state_implied_monthly.csv", "month", first), ("state_implied.csv", "quarter", first_q)):
            fields, rows = read(os.path.join(DATA, name))
            merged = keep[name] + [r for r in rows if r[col] >= cut]
            order = (("ticker", "product", "state", "month") if col == "month" else ("ticker", "quarter", "product"))
            merged.sort(key=lambda r: tuple(r[k] for k in order))   # panel.py's own order
            write(os.path.join(DATA, name), fields, merged)
    except Exception:
        for name in keep:
            shutil.copy(os.path.join(tmp, name), DATA)
        raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    import model
    model.main()
    # RSI Latin America: refresh this season's soccer-luck months, then re-run the estimate
    sys.path.insert(0, os.path.join(HERE, "latam"))
    try:
        import soccer_luck
        print("soccer luck refreshed from", soccer_luck.refresh())
    except Exception as e:
        print("::warning::soccer luck refresh failed, keeping committed months:", e)
    import latam_model
    latam_model.main()
    import build_page
    build_page.main()


if __name__ == "__main__":
    main()
