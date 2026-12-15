"""Catalog of every US state that publishes online sports betting (OSB) and/or
iGaming data. Drives the Sources sheet of the workbook and SOURCES.md.

status:
  automated - a module in tracker/states/ scrapes the regulator's own files every run
  delayed   - scraped automatically, but the regulator's site currently refuses or fails
              the scheduled run, so the newest month can arrive late (stored data is kept)
  secondary - the regulator's site refuses automated downloads, so figures come from a
              secondary publication (Covers.com, compiled from the regulator's reports);
              combined online + retail up to Aug 2025, online only from Sep 2025; may trail the regulator by a few weeks.
              Official numbers typed into data/manual/<st>.csv take priority.
  manual    - official data exists but can't be fetched automatically
              (bot wall etc.); paste numbers into data/manual/<st>.csv
  todo      - official source identified, scraper not written yet
  none      - legal, but the state publishes no usable public figures
"""

SOURCES = [
    # state, regulator, products, url, cadence/format, metrics published, notes, status
    ("CT", "Dept. of Consumer Protection (Gaming Division)", "OSB, iGaming, retail SB",
     "https://data.ct.gov/d/imqd-at3c  (iGaming) | https://data.ct.gov/d/xf6g-659c  (OSB)",
     "Monthly, open-data CSV by licensee", "Handle, GGR, promo wagered, promo deduction, GGR after promo, payment",
     "Promo deduction is capped by statute; 'ngr' = GGR after the capped deduction.", "automated"),
    ("PA", "Gaming Control Board (PGCB)", "OSB, iGaming (slots/tables/poker), retail SB",
     "https://gamingcontrolboard.pa.gov/news-and-transparency/revenue",
     "Monthly, Excel per fiscal year by casino", "OSB: handle, revenue, promo credits, taxable revenue, tax. iGaming: wagers, GGR, tax",
     "No promo deduction for iGaming, so iGaming NGR = GGR.", "automated"),
    ("NJ", "Division of Gaming Enforcement (DGE)", "OSB, iGaming, retail SB",
     "https://www.nj.gov/oag/ge/docs/Financials/PressRelease2026/October2026.pdf (pattern by month)",
     "Monthly PDF press release + per-casino tax returns (DGE-105/107)",
     "iGaming win by brand, OSB revenue by brand, handle, promo credits wagered, taxable OSB revenue, taxes",
     "Since Dec-2025 releases give completed-events handle (online+retail combined); earlier ones split handle online/retail (incl. futures).",
     "automated"),
    ("MI", "Gaming Control Board (MGCB)", "OSB, iGaming",
     "https://www.michigan.gov/mgcb/detroit-casinos/resources/revenues-and-wagering-tax-information",
     "Monthly, Excel per year by operator", "OSB: handle, gross receipts, adjusted gross receipts, tax. iGaming: gross receipts, AGR, tax",
     "Promo = DERIVED (gross - adjusted gross); MI deducts free play.", "automated"),
    ("OH", "Casino Control Commission (OCCC)", "OSB, retail SB",
     "https://dam.assets.ohio.gov/raw/upload/casinocontrol.ohio.gov/revenue-reports/2026/Sports/2026_Sports_Gaming_Revenue_Report10.xlsx",
     "Monthly, Excel per year (sheet per month) by proprietor", "Gross receipts (handle), winnings, voids, promotional, revenue, taxable revenue",
     "Promos reported but NOT deductible. The Commission moved its files to the state's asset server (dam.assets.ohio.gov) in late 2026; the yearly workbook is named after its latest month (Report10 = January-October). If that server fails, Covers.com fills newer months as a labelled SECONDARY fallback.", "automated"),
    ("IN", "Gaming Commission (IGC)", "OSB, retail SB",
     "https://www.in.gov/igc/publications/monthly-revenue/",
     "Monthly Excel (SW Tax Summary + SW Details by skin)", "Handle, gross receipts, taxable AGR, tax",
     "No promo data.", "automated"),
    ("TN", "Sports Wagering Council (SWC)", "OSB (online only)",
     "https://www.tn.gov/swac/reports.html", "Monthly PDF + CSV", "Handle, privilege tax",
     "Tax is 1.85% of HANDLE, so no GGR is published. SECONDARY FALLBACK: tn.gov refuses automated downloads (403). Each run still tries it first; months it cannot fetch take HANDLE from Covers.com's betting revenue tracker (compiled from the SWC's reports; within 1% of the SWC's Gross Handle in 2026), labelled SECONDARY. GGR stays the tracker's estimate (handle x other states' online hold).", "secondary"),
    ("IL", "Gaming Board (IGB)", "OSB, retail SB",
     "https://igb.illinois.gov/sports-wagering/sports-reports.html (form: igbapps.illinois.gov/SportsReports_AEM.aspx)",
     "Monthly, CSV via report form, by licensee", "Handle & payouts (completed events), State AGR, taxes",
     "No promo data. Operator = licensee (casino), not app brand.", "automated"),
    ("NY", "State Gaming Commission", "OSB",
     "https://gaming.ny.gov/revenue-reports", "Monthly Excel per operator + statewide (fiscal-year sheets)",
     "Handle, GGR, net revenue to education (tax)",
     "Mobile only: retail sportsbooks are inside each casino's own report. Tax = 'Net Revenue to Education' (51% of GGR + adjustments).", "automated"),
    ("MA", "Gaming Commission (MGC)", "OSB (Cat. 3), retail SB (Cat. 1)",
     "https://massgaming.com/regulations/revenue/ (archive: /regulations/revenue/revenue-report-archives/)",
     "Monthly PDF revenue report", "Wagers settled, accrual win, taxable gaming revenue, tax",
     "Promos are not deductible; 'NGR' = taxable revenue = win less the 0.25% federal excise tax.", "automated"),
    ("AZ", "Department of Gaming", "OSB, retail SB",
     "https://gaming.az.gov/resources/reports#current-adg-reports", "Monthly PDF (EW Website Revenue Report)",
     "Gross wagers, payouts, free-bet deduction, adjusted gross receipts, privilege fee", "Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; combined online + retail up to Aug 2025, online only from Sep 2025), labelled SECONDARY; official numbers entered in data/manual/az.csv replace them.", "secondary"),
    ("CO", "Division of Gaming", "OSB, retail SB",
     "https://sbg.colorado.gov/sports-betting-monthly-reports", "Monthly PDF summary", "Wagers, GGR, free bets, net sports betting proceeds, tax", "Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; combined online + retail up to Aug 2025, online only from Sep 2025), labelled SECONDARY; official numbers entered in data/manual/co.csv replace them.", "secondary"),
    ("VA", "Virginia Lottery", "OSB + retail SB (combined)",
     "https://rga.lis.virginia.gov/Published/2026/RD532 (monthly 'Sports Betting Report' letters to the General Assembly)", "Monthly PDF letter",
     "Wagers, winnings, eligible promotions, voids, AGR, tax", "No online/retail split. New letters found by probing RD numbers.", "automated"),
    ("NC", "State Lottery Commission", "OSB",
     "https://ncgaming.gov/ (files via https://ncgaming.gov/wp-json/wp/v2/media?search=report)",
     "Fiscal-year PDF, re-posted monthly", "Paid + promo wagers, winnings, gross wagering revenue, estimated tax",
     "Statewide only (no operator split). Handle includes promo wagers. Launched 11 Mar 2024.", "automated"),
    ("MD", "Lottery and Gaming", "OSB, retail SB",
     "https://www.mdgaming.com/maryland-sports-wagering/revenue-reports/ (files via the site's media API)",
     "Monthly Excel by licensee", "Handle, prizes, promo play, taxable win, contribution to the state",
     "GGR is DERIVED as handle - prizes. Several apps are listed only by partner licensee ('(M)' rows); the app for each is mapped in data/operator_map_overrides.csv.", "automated"),
    ("WV", "West Virginia Lottery", "OSB, retail SB, iGaming (by app and casino)",
     "https://business.wvlottery.com/resourcesPayments (Other reports: Sports_Wagering_Monthly_Summary_by_Skin.zip, i-Gaming_Monthly_Summary_by_Skin.zip, weekly Sports_Wagering.zip / i-Gaming.zip)",
     "Monthly Excel by skin + casino; weekly Excel summaries",
     "Handle (tickets sold) and taxable revenue by skin; weekly written/voids/cashed/taxable",
     "Sports taxable revenue = written - voids - cashed (no promo deduction) = GGR. iGaming taxable revenue = AGR (ngr). Newest month not yet in the monthly file is built from weekly summaries (split by day, marked ESTIMATE). Tax derived at 10% / 15%.", "automated"),
    ("DE", "Delaware Lottery", "Sports Lottery (online+retail), iGaming",
     "https://www.delottery.com/More/iGaming/Monthly-Net-Proceeds | https://www.delottery.com/Sports-Lottery/Monthly-Net-Proceeds", "Monthly HTML tables per fiscal year",
     "iGaming bets, promo, NGR by game & casino; sports sales, amount won, state share", "iGaming GGR = the Lottery's reported Total Net Gaming Revenue (tables + video + poker, after promo deductions). Sports months are Lottery accounting periods (4-5 weeks).", "automated"),
    ("RI", "Rhode Island Lottery", "OSB, retail SB, iGaming",
     "https://www.rilot.com/en-us/about-us/financials.html", "Fiscal-year PDFs (Sportsbook Summary, iGaming Website Data)",
     "Write/wagers, payouts/prizes, book revenue / NGR", "No promo figures.", "automated"),
    ("KS", "Kansas Lottery", "OSB, retail SB",
     "https://www.kslottery.gov/publications/sports-monthly-detail-breakdown/", "Monthly PDF (summary + detail)", "Settled wagers, promo deductions, net revenue, state share", "Regulator's site refuses automated downloads (firewall), so the official monthly PDF is saved by hand into data/manual/pdfs/ks/ and read automatically: online and retail by app (settled wagers = handle; settled wagers minus prizes = GGR; promotional deductions; net revenues = NGR; state share = tax). Months without a PDF come from Covers.com's revenue tracker (combined online + retail up to Aug 2025, online only from Sep 2025), labelled SECONDARY.", "secondary"),
    ("IA", "Racing and Gaming Commission", "OSB, retail SB",
     "https://irgc.iowa.gov/publications-reports/sports-wagering-revenue", "Monthly PDF by casino (+ FY PDFs in archive)", "Handle, payouts, net receipts, state tax", "No promo figures.", "automated"),
    ("KY", "Horse Racing and Gaming Corp.", "OSB, retail SB",
     "https://public.tableau.com/app/profile/khrc.sports.wagering/viz/SportsWageringMarketReport/SWStory", "Tableau Public dashboard",
     "Handle, AGR, excise tax", "Published only as a Tableau dashboard with downloads switched off by the publisher. Figures come from Covers.com's betting revenue tracker (compiled from these reports), labelled SECONDARY. Covers' Kentucky figures are online only from Sep 2025 (Oct 2026 handle $325,070,381 vs the dashboard's online Grand Total $325,070,382) and combined before (Aug 2025: $193.1M = online $187.5M + retail $5.5M). The dashboard also shows online by app (FanDuel, DraftKings, bet365...), readable on screen but not downloadable; official numbers entered in data/manual/ky.csv replace Covers'.", "secondary"),
    ("LA", "State Police - Gaming Enforcement (Gaming Audit)", "OSB, retail SB",
     "https://lsp.org/about/leadershipsections/bureau-of-investigation/gaming-enforcement-division/gaming-revenue-reports/", "Monthly xlsx + PDF (mobile, retail), FY history sheets",
     "Wagers written, promo deduction, net proceeds, taxes paid", "", "automated"),
    ("ME", "Gambling Control Unit", "OSB",
     "https://www.maine.gov/dps/gcu/sports-wagering/sports-wagering-revenue", "Monthly PDF per operator",
     "Handle, GGR, promo, AGR", "iGaming legalised 2026 but not launched as of Dec 2026. Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; combined online + retail up to Aug 2025, online only from Sep 2025), labelled SECONDARY; official numbers entered in data/manual/me.csv replace them.", "secondary"),
    ("MO", "Gaming Commission", "OSB, retail SB",
     "http://mgc.dps.mo.gov/SportsWagering/sw_financials/rb_SWFin_main.html", "Monthly PDF", "Handle, promo credits, revenue, tax", "Launched Dec 2025. Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; combined online + retail up to Aug 2025, online only from Sep 2025), labelled SECONDARY; official numbers entered in data/manual/mo.csv replace them.", "secondary"),
    ("DC", "Office of Lottery and Gaming (OLG)", "OSB (Class C), stadium + retail SB (Class A/B)",
     "https://dclottery.com/olg/financials", "Monthly HTML page per month, by licensee",
     "Handle, payouts, GGR, tax",
     "Class C = citywide mobile (osb). Class A stadium books (Caesars, BetMGM, FanDuel) also take app bets inside a zone around the venue; counted as retail. 'Corrected' pages replace originals.", "automated"),
    ("NH", "New Hampshire Lottery", "OSB, retail SB (DraftKings monopoly)",
     "https://www.nhlottery.com/About-Us/Financial-Reports (Sports Betting Summary FYxx PDFs)", "Monthly rows in one PDF per fiscal year",
     "Handle, GGR, state revenue share (mobile / retail / combined)", "State share of GGR under the DraftKings contract recorded as tax.", "automated"),
    ("VT", "Dept. of Liquor and Lottery", "OSB",
     "https://liquorandlottery.vermont.gov/monthly-reports", "Monthly PDF", "Handle, payouts, promos+voids+tax (combined), AGR, state revenue share", "Some months are not posted.", "automated"),
    ("WY", "Gaming Commission", "OSB",
     "https://gaming.wyo.gov/revenue-reports/financial-reports/combined-wagering-activity-reports (+ archive pages)",
     "Monthly Combined Wagering Activity PDF on Google Drive, by operator",
     "Wagers, cash + non-cash payouts, GGR, taxable GGR, tax", "Promo = DERIVED (GGR - taxable GGR).", "automated"),
    ("AR", "DFA / Racing Commission", "OSB, retail SB", "https://www.dfa.arkansas.gov/office/excise-tax-administration/miscellaneous-tax/casino-gaming-and-sports-wagering/", "Monthly PDF (tax only)", "Casino gaming + sports wagering tax, combined",
     "Left out: the state publishes only one monthly tax figure for casino gaming and sports wagering together, with no sports-only handle or revenue.", "none"),
    ("OR", "Oregon Lottery (DraftKings)", "OSB",
     "https://private.filesanywhere.com/guest/fs?v=906b648b8e65a9aa729e&C=915 (the Lottery's shared folder 'Oregon Lottery Sports Betting Reports')",
     "Monthly PDF (from DraftKings' 'OR Monthly Bet Type Summary')", "Turnover (handle), GGR, margin",
     "DraftKings is the only online operator. Excludes tribal sports betting. Downloaded with a headless browser because the share only works in one.", "automated"),
    ("NV", "Gaming Control Board", "OSB (mobile), retail SB",
     "https://www.gaming.nv.gov/about-us/gaming-revenue-information-gri/", "Monthly PDF (Gaming Revenue Report)",
     "Sports Pool win and win %, with Sports - Mobile shown separately",
     "Statewide table, current month. Online = 'Sports - Mobile' (wagers from phones, computers, tablets); retail = Sports Pool minus Mobile. Nevada publishes win (GGR) and win percent, not handle: handle is DERIVED as win / win %, which is rounded to two decimals (about +/-0.1%). No operator split; no online casino (Nevada allows online poker only).", "automated"),
    ("MT", "Montana Lottery (Sports Bet Montana)", "Lottery sportsbook (terminals + on-premises app)",
     "https://montanalottery.com/news/ (weekly releases; read via the site's WordPress posts API)", "Weekly news post",
     "Handle, payout, GGR", "Weeks are split by day into calendar months; months with a missing week are scaled up and marked ESTIMATE.", "automated"),
    ("FL", "Seminole Tribe (Hard Rock Bet)", "OSB", "-", "-", "-", "Tribal compact; no public monthly figures.", "none"),
    ("WA", "Tribal casinos", "Retail SB", "-", "-", "-", "Tribal; no public figures.", "none"),
    ("NE", "Racing and Gaming Commission", "Retail SB", "https://nrgc.nebraska.gov/", "Annual/limited", "-", "Retail only, limited reporting.", "none"),
    ("ND", "Tribal casinos", "Retail SB", "-", "-", "-", "No public figures.", "none"),
    ("NM", "Tribal casinos", "Retail SB", "-", "-", "-", "No public figures.", "none"),
    ("WI", "Tribal casinos", "Retail SB", "-", "-", "-", "No public figures.", "none"),
]

FIELDS = ["state", "regulator", "products", "url", "cadence", "metrics", "notes", "status"]


def as_dicts():
    return [dict(zip(FIELDS, s)) for s in SOURCES]


def write_markdown(path):
    """SOURCES.md: the catalog as a table, grouped by status."""
    order = {"automated": 0, "delayed": 1, "secondary": 2, "manual": 3, "todo": 4, "none": 5}
    head = {"automated": "Automated (scraped every run)",
            "delayed": "Automated, but may be delayed (regulator site blocks or fails the scheduled run)",
            "secondary": "Secondary source (regulator blocks downloads; Covers.com figures: online only from Sep 2025, online + retail before)",
            "manual": "Manual entry (official data exists but blocks automated download)",
            "todo": "Source identified, not automated yet",
            "none": "No usable public data"}
    out = ["# Sources", "",
           "Generated from `tracker/sources.py`. Every number in the workbook carries the URL of the",
           "exact file it came from (Data sheet, `source_url` column).", ""]
    rows = sorted(as_dicts(), key=lambda d: (order[d["status"]], d["state"]))
    for status in order:
        group = [d for d in rows if d["status"] == status]
        if not group:
            continue
        out += [f"## {head[status]} ({len(group)})", "",
                "| State | Regulator | Products | Source | Format | Metrics | Notes |",
                "|---|---|---|---|---|---|---|"]
        for d in group:
            url = " / ".join(f"<{u.split(' ')[0]}>" if u.startswith("http") else u
                             for u in d["url"].split(" | "))
            cells = [d["state"], d["regulator"], d["products"], url, d["cadence"], d["metrics"], d["notes"]]
            out.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
        out.append("")
    with open(path, "w") as f:
        f.write("\n".join(out))
