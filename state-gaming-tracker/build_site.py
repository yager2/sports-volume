"""Export the tracker's data as site/data.json for the web dashboard (site/index.html).

The page is static: open site/index.html through any web server (GitHub Pages,
`python -m http.server -d site`, or a hosted artifact) and it fetches data.json.

data.json layout
  months   : ["2024-01", ...]                      every month on file, ascending
  states   : {ST: {name, status, regulator, url, notes, products}}  all 40 catalogued states
  totals   : {"ST|vertical|metric": [value or null per month]}
  est      : {"ST|vertical|metric": {month index: label}}  estimated (not reported) values
  combined : ["ST", ...]  states whose "online sports" series is online + retail combined
  src      : {"ST|vertical|metric": [url per month or null]}  (url index into urls)
  urls     : [url, ...]
  ops      : {"ST|vertical|metric": [[reported name, brand, parent, [values per month]], ...]}
  parents  : display order of parent companies
  rollup   : parents that count toward company totals (brand known)

vertical is "osb" (online sports; falls back to the combined sb_total where a state
publishes no online/retail split), "igaming" (retail-only sportsbook figures are not exported).
"""
import csv
import json
import os
import re
from collections import defaultdict
from datetime import date

from tracker.operators import NOT_REPORTED, PARENT_ORDER, STATE_RUN, allocate, classify, in_rollup
from tracker.sources import as_dicts
from tracker.weekly import basis

HERE = os.path.dirname(os.path.abspath(__file__))
METRICS = ["handle", "ggr", "ngr", "promo", "tax"]

# where the standalone page links its downloads; the Pages copy serves encrypted copies instead
RAW = "https://github.com/yager2/sports-volume/raw/main/state-gaming-tracker/"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
# GitHub Pages folders (docs/<folder>/), hard to guess on purpose; the pages ask for a passcode
PAGE_DIR = "state-lt84go1aygvj"
USREV_DIR = "usrev-dcd0uqctkgth"   # the US revenue model page (us-revenue/build_page.py)


def build(long_csv=os.path.join(HERE, "data", "all_states_long.csv"),
          out=os.path.join(HERE, "site", "data.json")):
    rows = list(csv.DictReader(open(long_csv, newline="", encoding="utf-8")))
    months = sorted({r["period"] for r in rows})
    mi = {m: i for i, m in enumerate(months)}
    urls, ui = [], {}

    def uidx(u):
        if u not in ui:
            ui[u] = len(urls)
            urls.append(u)
        return ui[u]

    tot = defaultdict(dict)          # (st, product, metric) -> {period: (value, url)}
    est = defaultdict(dict)          # same key -> {period: label} for ESTIMATE rows
    wk = defaultdict(dict)           # same key -> {period: "Weekly reports: N of M days"}
    ops = defaultdict(lambda: defaultdict(dict))
    for r in rows:
        if r["metric"] not in METRICS or not r["value"]:
            continue
        v = float(r["value"])
        key = (r["state"], r["product"], r["metric"])
        if r["operator"] == "TOTAL":
            tot[key][r["period"]] = (v, r["source_url"])
            if r["label"].startswith("ESTIMATE:"):
                est[key][r["period"]] = r["label"]
            b = basis(r["label"])
            if b:
                wk[key][r["period"]] = b
        elif r["product"] in ("osb", "igaming"):
            d = ops[key][r["operator"]]
            d[r["period"]] = d.get(r["period"], 0.0) + v

    states_with = defaultdict(set)
    for st, prod, _ in tot:
        states_with[st].add(prod)
    # Secondary-source states (combined online + retail from Covers.com): hand-entered
    # official online figures take over only once they cover as many months, so a few
    # typed-in months never wipe out the history.
    # Covers-only states switch basis by month (combined until Aug 2025, online after):
    # merge into one online series, filling months without an online figure from the
    # combined one, and remember which months are combined (comb_months).
    comb_months = defaultdict(set)
    for st in list(states_with):
        if {"osb", "sb_total"} <= states_with[st]:
            n = lambda prod: len(tot.get((st, prod, "ggr"), {}) or tot.get((st, prod, "handle"), {}))
            secondary_mix = any(str(u).find("covers.com") >= 0 for (v, u) in tot.get((st, "sb_total", "handle"), {}).values())
            if secondary_mix:
                for met in ("handle", "ggr"):
                    comb = tot.get((st, "sb_total", met), {})
                    onl = tot.setdefault((st, "osb", met), {})
                    for p, vu in comb.items():
                        if p not in onl:
                            onl[p] = vu
                            comb_months[st].add(p)
                states_with[st].discard("sb_total")
            elif n("osb") < n("sb_total"):
                states_with[st].discard("osb")

    totals, src, combined, est_out, basis_out = {}, {}, set(), {}, {}
    for (st, prod, met), series in tot.items():
        if prod == "igaming":
            vert = "igaming"
        elif prod == "osb" and "osb" in states_with[st]:
            vert = "osb"
        elif prod == "sb_total" and "osb" not in states_with[st]:
            vert = "osb"
            combined.add(st)
        else:
            continue
        k = f"{st}|{vert}|{met}"
        vals = [None] * len(months)
        us = [None] * len(months)
        for p, (v, u) in series.items():
            vals[mi[p]] = round(v)
            us[mi[p]] = uidx(u)
        totals[k], src[k] = vals, us
        for p, b in wk.get((st, prod, met), {}).items():
            basis_out.setdefault(f"{st}|{vert}", {})[str(mi[p])] = b
        if est.get((st, prod, met)):
            est_out[k] = {str(mi[p]): lab for p, lab in est[(st, prod, met)].items()}

    # Online casino is tracked on GGR only. A state that publishes no iGaming GGR
    # but does publish its taxable revenue (WV) shows that figure, flagged.
    proxy = {}
    for st in {k.split("|")[0] for k in totals if k.split("|")[1] == "igaming"}:
        g, n = f"{st}|igaming|ggr", f"{st}|igaming|ngr"
        if g not in totals and n in totals:
            totals[g], src[g] = totals[n], src[n]
            if n in est_out:
                est_out[g] = est_out[n]
            proxy[g] = (f"{st} publishes no online casino GGR; its reported taxable revenue "
                        "(adjusted gross receipts) is shown instead")
            for (st2, prod, met), by_name in list(ops.items()):
                if st2 == st and prod == "igaming" and met == "ngr" and (st, prod, "ggr") not in ops:
                    ops[(st, prod, "ggr")] = by_name
    # Michigan publishes no promo line; its promo is DERIVED as gross minus adjusted gross
    # receipts (see tracker/states/mi.py). Do the same per operator so promos can be compared
    # by company.
    for (st, prod, met) in list(ops):
        if met != "ggr" or (st, prod, "promo") in ops or (st, prod, "ngr") not in ops:
            continue
        lab = next((r["label"] for r in rows if r["state"] == st and r["product"] == prod
                    and r["metric"] == "promo" and r["operator"] == "TOTAL"), "")
        if not lab.startswith("DERIVED: Gross"):
            continue
        g, n = ops[(st, prod, "ggr")], ops[(st, prod, "ngr")]
        ops[(st, prod, "promo")] = {name: {p: g[name][p] - n[name][p] for p in g[name] if p in n.get(name, {})}
                                    for name in g if name in n}
    op_out = {}
    for (st, prod, met), by_name in ops.items():
        if met not in ("handle", "ggr", "ngr", "promo"):
            continue
        lst = []
        for name, series in by_name.items():
            alloc = allocate(st, name, prod)
            for brand, parent, frac, _ in alloc:
                vals = [None] * len(months)
                for p, v in series.items():
                    vals[mi[p]] = round(v * frac)
                label = name if len(alloc) == 1 else f"{name} → {brand} ({frac:.0%} assumed)"
                lst.append([label, brand, parent, vals])
        lst.sort(key=lambda x: -sum(v or 0 for v in x[3][-12:]))
        op_out[f"{st}|{prod}|{met}"] = lst

    catalog = {}
    for d in as_dicts():
        catalog[d["state"]] = {k: d[k] for k in ("status", "regulator", "url", "notes", "products", "metrics")}

    data = {
        "built": date.today().isoformat(),
        "months": months,
        "states": catalog,
        "totals": totals,
        "src": src,
        "urls": urls,
        "combined": sorted(combined | set(comb_months)),
        # months (index into months) whose online-sports figure is online + retail combined,
        # for states that switch basis; states in "combined" but not here are combined throughout
        "comb_months": {st: sorted(mi[p] for p in ps if p in mi) for st, ps in comb_months.items()},
        "est": est_out,
        "proxy": proxy,
        "basis": basis_out,
        "ops": op_out,
        "parents": PARENT_ORDER + [NOT_REPORTED, STATE_RUN],
        "rollup": [p for p in PARENT_ORDER if in_rollup(p)],
    }
    os.makedirs(os.path.dirname(out), exist_ok=True)
    blob = json.dumps(data, separators=(",", ":"))
    with open(out, "w", encoding="utf-8") as f:
        f.write(blob)
    page = open(os.path.join(HERE, "site", "index.html"), encoding="utf-8").read()
    # Standalone copy: data inlined, so it opens straight from disk (no web server, no host).
    inline = "<script>window.SGR_DATA=" + blob.replace("</", "<\\/") + "</script>\n<script>"
    standalone = page.replace("<script>\n{", inline + "\n{", 1)
    with open(os.path.join(HERE, "state_gaming_dashboard.html"), "w", encoding="utf-8") as f:
        f.write(standalone)
    # GitHub Pages copy, behind a passcode in a hard-to-guess folder (see tracker/pagecrypt.py).
    # Only the page itself and encrypted files go there: never the data in the clear.
    docs = os.path.join(os.path.dirname(HERE), "docs")
    if os.path.isdir(docs):
        publish_pages(page, data, long_csv, os.path.join(docs, PAGE_DIR))
    return out


def publish_pages(page, data, long_csv, page_dir):
    from tracker import pagecrypt
    os.makedirs(page_dir, exist_ok=True)
    head = page.index("<title>")
    page = (page[:head] + pagecrypt.HEAD_META + "<title>Dashboard</title>"
            + page[page.index("</title>") + len("</title>"):])
    page = re.sub(r'<meta name="claude:search"[^>]*>\n?', "", page)
    page = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "\n" + pagecrypt.lock_html("stateDashKey"), page, count=1)
    load = 'fetch("data.json").then(r=>{if(!r.ok)throw new Error(r.status);return r.json()})'
    assert page.count(load) == 1, "data loading line changed in site/index.html"
    page = page.replace(load, "PAGE_LOCK.data()")
    for name, mime in (("state_gaming_tracker.xlsx", XLSX), ("data/all_states_long.csv", "text/csv")):
        a = f'<a href="{RAW}{name}" download'
        assert page.count(a) == 1, "download link changed in site/index.html: " + name
        page = page.replace(a, f'<a href="#" data-enc="{os.path.basename(name)}" data-mime="{mime}"')
    page = page.replace('href="us-revenue/"', f'href="../{USREV_DIR}/"')
    with open(os.path.join(page_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    files = {}
    xlsx = os.path.join(HERE, "state_gaming_tracker.xlsx")
    if os.path.exists(xlsx):
        raw = open(xlsx, "rb").read()
        files["state_gaming_tracker.xlsx"] = (raw, pagecrypt.xlsx_fingerprint_source(raw))
    if os.path.exists(long_csv):
        raw = open(long_csv, "rb").read()
        files["all_states_long.csv"] = (raw, None)
    print("encrypted page data written:", pagecrypt.publish(page_dir, data, files))


if __name__ == "__main__":
    p = build()
    print(p, os.path.getsize(p) // 1024, "KB")
