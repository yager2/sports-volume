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


def extend_manual_templates():
    """Keep each hand-entry file one row pair (handle, ggr) per month up to last month,
    so the person updating it only has to type numbers into the value column."""
    today = datetime.now(timezone.utc)
    last = f"{today.year if today.month > 1 else today.year - 1}-{(today.month - 1) or 12:02d}"
    for p in sorted(glob.glob(os.path.join(DATA_DIR, "manual", "*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        tmpl = {r["metric"]: r for r in rows if r.get("operator") in ("", "TOTAL") and r.get("product") == "osb"}
        if not rows or not {"handle", "ggr"} <= set(tmpl):
            continue
        have = {(r["period"], r["metric"]) for r in rows}
        y, m = map(int, max(r["period"] for r in rows).split("-"))
        add = []
        while True:
            m += 1
            if m > 12:
                y, m = y + 1, 1
            per = f"{y}-{m:02d}"
            if per > last:
                break
            for met in ("handle", "ggr"):
                if (per, met) not in have:
                    add.append({**tmpl[met], "period": per, "value": ""})
        if add:
            with open(p, "a", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=list(rows[0].keys())).writerows(add)


def combine() -> str:
    out = os.path.join(DATA_DIR, "all_states_long.csv")
    rows = []
    for p in sorted(glob.glob(os.path.join(STATE_DIR, "*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            rows += list(csv.DictReader(f))
    # hand-entered figures for states that can't be scraped (data/manual/<st>.csv,
    # same columns). A scraped figure always wins over a manual one.
    extend_manual_templates()
    key = lambda r: (r["state"], r["period"], r["product"], r["operator"], r["metric"])
    # a regulator figure always wins; a hand-entered (official) figure replaces a SECONDARY one
    have = {key(r) for r in rows if not (r.get("label") or "").startswith("SECONDARY")}
    secondary = {key(r): i for i, r in enumerate(rows) if (r.get("label") or "").startswith("SECONDARY")}
    drop = set()
    # hand-entered figures BY APP (data/manual/apps/<st>.csv): complete months only; their
    # sum also becomes the statewide online total for that month
    from tracker import manual_apps
    manual_apps.extend_templates()
    app_rows = manual_apps.rows()
    sums = {}
    for r in app_rows:
        k = (r["state"], r["period"], "osb", r["operator"], r["metric"])
        if k in have:
            continue
        rows.append({c: r.get(c, "") for c in COLUMNS})
        t = (r["state"], r["period"], "osb", "TOTAL", r["metric"])
        sums[t] = sums.get(t, 0.0) + float(r["value"])
    for t, v in sums.items():
        if t in have:
            continue
        if t in secondary:
            drop.add(secondary[t])
        rows.append(dict(zip(("state", "period", "product", "operator", "metric"), t),
                         value=round(v, 2), label="Online total = sum of the apps entered by hand [manual entry]",
                         source_url=manual_apps.APPS[t[0]][3]))
        have.add(t)
    for p in sorted(glob.glob(os.path.join(DATA_DIR, "manual", "*.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                # forgiving about how a number is typed: "$1,234,567" or "(12,345)" work too
                v = (r.get("value") or "").strip().replace("$", "").replace(",", "").replace(" ", "")
                if v.startswith("(") and v.endswith(")"):
                    v = "-" + v[1:-1]
                if not v or (r.get("state") or "").startswith("#"):
                    continue
                try:
                    float(v)
                except ValueError:
                    print(f"  manual entry skipped (not a number): {os.path.basename(p)} {r.get('period')} {r.get('metric')} = {r.get('value')!r}")
                    continue
                r["value"] = v
                r.setdefault("operator", "TOTAL")
                r["operator"] = r["operator"] or "TOTAL"
                k = key(r)
                if k not in have:
                    if k in secondary:
                        drop.add(secondary[k])
                    have.add(k)
                    r["label"] = (r.get("label") or "") + " [manual entry]"
                    rows.append({c: r.get(c, "") for c in COLUMNS})
    if drop:
        rows = [r for i, r in enumerate(rows) if i not in drop]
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
        try:  # store formula results so previews (phones, Gmail, Drive) aren't blank
            from tracker.fill_values import fill
            print("workbook values filled (cells, errors):", fill(os.path.join(os.path.dirname(os.path.abspath(__file__)), "state_gaming_tracker.xlsx")))
        except Exception as e:
            print("workbook values NOT filled:", e)
        import build_site
        print("dashboard data:", build_site.build())


if __name__ == "__main__":
    main(sys.argv[1:])
