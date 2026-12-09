"""Scrape every state, store per-state CSVs, rebuild the combined file and
the Excel workbook.

  python run.py              # all states
  python run.py pa ct        # just these
  python run.py --no-excel   # skip the workbook

One state failing never stops the others: its last good CSV in
data/states/ is kept and the failure is listed in data/run_log.txt.
"""

import csv
import glob
import importlib
import os
import pkgutil
import sys
import time
import traceback
from datetime import datetime, timezone

from tracker import states as states_pkg
from tracker.common import COLUMNS, DATA_DIR, STATE_DIR, save_state


def all_states():
    return sorted(m.name for m in pkgutil.iter_modules(states_pkg.__path__) if not m.name.startswith("_"))


def combine() -> str:
    out = os.path.join(DATA_DIR, "all_states_long.csv")
    rows = []
    for p in sorted(glob.glob(os.path.join(STATE_DIR, "*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            rows += list(csv.DictReader(f))
    # hand-entered figures for states that can't be scraped (data/manual/<st>.csv,
    # same columns). A scraped figure always wins over a manual one.
    have = {(r["state"], r["period"], r["product"], r["operator"], r["metric"]) for r in rows}
    for p in sorted(glob.glob(os.path.join(DATA_DIR, "manual", "*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if not r.get("value") or r["state"].startswith("#"):
                    continue
                r.setdefault("operator", "TOTAL")
                r["operator"] = r["operator"] or "TOTAL"
                k = (r["state"], r["period"], r["product"], r["operator"], r["metric"])
                if k not in have:
                    r["label"] = (r.get("label") or "") + " [manual entry]"
                    rows.append({c: r.get(c, "") for c in COLUMNS})
    # labelled estimates for figures a state does not publish (see tracker/estimates.py)
    from tracker.estimates import tennessee_ggr
    rows += [{c: r.get(c, "") for c in COLUMNS} for r in tennessee_ggr(rows)]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return out


def main(argv):
    want = [a.lower() for a in argv if not a.startswith("--")]
    names = want or all_states()
    log = []
    for name in names:
        t0 = time.time()
        try:
            mod = importlib.import_module(f"tracker.states.{name}")
            rows = mod.scrape()
            n = save_state(mod.STATE, rows)
            tot = [r for r in rows if r.operator == "TOTAL"]
            last = max((r.period for r in tot), default="-")
            msg = f"OK    {name.upper():3} {len(rows):6} rows scraped, {n:6} stored, latest {last}  ({time.time()-t0:.0f}s)"
        except Exception as e:
            msg = f"FAIL  {name.upper():3} {type(e).__name__}: {e}"
            traceback.print_exc()
        print(msg, flush=True)
        log.append(msg)
    combine()
    from tracker.sources import write_markdown
    write_markdown(os.path.join(os.path.dirname(os.path.abspath(__file__)), "SOURCES.md"))
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(os.path.join(DATA_DIR, "run_log.txt"), "w") as f:
        f.write(f"run {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}\n" + "\n".join(log) + "\n")
    if "--no-excel" not in argv:
        import build_workbook
        print("workbook:", build_workbook.build())
        import build_site
        print("dashboard data:", build_site.build())


if __name__ == "__main__":
    main(sys.argv[1:])
