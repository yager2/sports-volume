# Sources

Generated from `tracker/sources.py`. Every number in the workbook carries the URL of the
exact file it came from (Data sheet, `source_url` column).

## Automated (scraped every run) (22)

| State | Regulator | Products | Source | Format | Metrics | Notes |
|---|---|---|---|---|---|---|
| CT | Dept. of Consumer Protection (Gaming Division) | OSB, iGaming, retail SB | <https://data.ct.gov/d/imqd-at3c> / <https://data.ct.gov/d/xf6g-659c> | Monthly, open-data CSV by licensee | Handle, GGR, promo wagered, promo deduction, GGR after promo, payment | Promo deduction is capped by statute; 'ngr' = GGR after the capped deduction. |
| DC | Office of Lottery and Gaming (OLG) | OSB (Class C), stadium + retail SB (Class A/B) | <https://dclottery.com/olg/financials> | Monthly HTML page per month, by licensee | Handle, payouts, GGR, tax | Class C = citywide mobile (osb). Class A stadium books (Caesars, BetMGM, FanDuel) also take app bets inside a zone around the venue; counted as retail. 'Corrected' pages replace originals. |
| DE | Delaware Lottery | Sports Lottery (online+retail), iGaming | <https://www.delottery.com/More/iGaming/Monthly-Net-Proceeds> / <https://www.delottery.com/Sports-Lottery/Monthly-Net-Proceeds> | Monthly HTML tables per fiscal year | iGaming bets, promo, NGR by game & casino; sports sales, amount won, state share | iGaming GGR = the Lottery's reported Total Net Gaming Revenue (tables + video + poker, after promo deductions). Sports months are Lottery accounting periods (4-5 weeks). |
| IA | Racing and Gaming Commission | OSB, retail SB | <https://irgc.iowa.gov/publications-reports/sports-wagering-revenue> | Monthly PDF by casino (+ FY PDFs in archive) | Handle, payouts, net receipts, state tax | No promo figures. |
| IL | Gaming Board (IGB) | OSB, retail SB | <https://igb.illinois.gov/sports-wagering/sports-reports.html> | Monthly, CSV via report form, by licensee | Handle & payouts (completed events), State AGR, taxes | No promo data. Operator = licensee (casino), not app brand. |
| IN | Gaming Commission (IGC) | OSB, retail SB | <https://www.in.gov/igc/publications/monthly-revenue/> | Monthly Excel (SW Tax Summary + SW Details by skin) | Handle, gross receipts, taxable AGR, tax | No promo data. |
| LA | State Police - Gaming Enforcement (Gaming Audit) | OSB, retail SB | <https://lsp.org/about/leadershipsections/bureau-of-investigation/gaming-enforcement-division/gaming-revenue-reports/> | Monthly xlsx + PDF (mobile, retail), FY history sheets | Wagers written, promo deduction, net proceeds, taxes paid |  |
| MA | Gaming Commission (MGC) | OSB (Cat. 3), retail SB (Cat. 1) | <https://massgaming.com/regulations/revenue/> | Monthly PDF revenue report | Wagers settled, accrual win, taxable gaming revenue, tax | Promos are not deductible; 'NGR' = taxable revenue = win less the 0.25% federal excise tax. |
| MD | Lottery and Gaming | OSB, retail SB | <https://www.mdgaming.com/maryland-sports-wagering/revenue-reports/> | Monthly Excel by licensee | Handle, prizes, promo play, taxable win, contribution to the state | GGR is DERIVED as handle - prizes. Several apps are listed only by partner licensee ('(M)' rows); the app for each is mapped in data/operator_map_overrides.csv. |
| MI | Gaming Control Board (MGCB) | OSB, iGaming | <https://www.michigan.gov/mgcb/detroit-casinos/resources/revenues-and-wagering-tax-information> | Monthly, Excel per year by operator | OSB: handle, gross receipts, adjusted gross receipts, tax. iGaming: gross receipts, AGR, tax | Promo = DERIVED (gross - adjusted gross); MI deducts free play. |
| MT | Montana Lottery (Sports Bet Montana) | Lottery sportsbook (terminals + on-premises app) | <https://montanalottery.com/news/> | Weekly news post | Handle, payout, GGR | Weeks are split by day into calendar months; months with a missing week are scaled up and marked ESTIMATE. |
| NC | State Lottery Commission | OSB | <https://ncgaming.gov/> | Fiscal-year PDF, re-posted monthly | Paid + promo wagers, winnings, gross wagering revenue, estimated tax | Statewide only (no operator split). Handle includes promo wagers. Launched 11 Mar 2024. |
| NH | New Hampshire Lottery | OSB, retail SB (DraftKings monopoly) | <https://www.nhlottery.com/About-Us/Financial-Reports> | Monthly rows in one PDF per fiscal year | Handle, GGR, state revenue share (mobile / retail / combined) | State share of GGR under the DraftKings contract recorded as tax. |
| NJ | Division of Gaming Enforcement (DGE) | OSB, iGaming, retail SB | <https://www.nj.gov/oag/ge/docs/Financials/PressRelease2026/October2026.pdf> | Monthly PDF press release + per-casino tax returns (DGE-105/107) | iGaming win by brand, OSB revenue by brand, handle, promo credits wagered, taxable OSB revenue, taxes | Since Dec-2025 releases give completed-events handle (online+retail combined); earlier ones split handle online/retail (incl. futures). |
| NY | State Gaming Commission | OSB | <https://gaming.ny.gov/revenue-reports> | Monthly Excel per operator + statewide (fiscal-year sheets) | Handle, GGR, net revenue to education (tax) | Mobile only: retail sportsbooks are inside each casino's own report. Tax = 'Net Revenue to Education' (51% of GGR + adjustments). |
| OR | Oregon Lottery (DraftKings) | OSB | <https://private.filesanywhere.com/guest/fs?v=906b648b8e65a9aa729e&C=915> | Monthly PDF (from DraftKings' 'OR Monthly Bet Type Summary') | Turnover (handle), GGR, margin | DraftKings is the only online operator. Excludes tribal sports betting. Downloaded with a headless browser because the share only works in one. |
| PA | Gaming Control Board (PGCB) | OSB, iGaming (slots/tables/poker), retail SB | <https://gamingcontrolboard.pa.gov/news-and-transparency/revenue> | Monthly, Excel per fiscal year by casino | OSB: handle, revenue, promo credits, taxable revenue, tax. iGaming: wagers, GGR, tax | No promo deduction for iGaming, so iGaming NGR = GGR. |
| RI | Rhode Island Lottery | OSB, retail SB, iGaming | <https://www.rilot.com/en-us/about-us/financials.html> | Fiscal-year PDFs (Sportsbook Summary, iGaming Website Data) | Write/wagers, payouts/prizes, book revenue / NGR | No promo figures. |
| VA | Virginia Lottery | OSB + retail SB (combined) | <https://rga.lis.virginia.gov/Published/2026/RD532> | Monthly PDF letter | Wagers, winnings, eligible promotions, voids, AGR, tax | No online/retail split. New letters found by probing RD numbers. |
| VT | Dept. of Liquor and Lottery | OSB | <https://liquorandlottery.vermont.gov/monthly-reports> | Monthly PDF | Handle, payouts, promos+voids+tax (combined), AGR, state revenue share | Some months are not posted. |
| WV | West Virginia Lottery | OSB, retail SB, iGaming (by app and casino) | <https://business.wvlottery.com/resourcesPayments> | Monthly Excel by skin + casino; weekly Excel summaries | Handle (tickets sold) and taxable revenue by skin; weekly written/voids/cashed/taxable | Sports taxable revenue = written - voids - cashed (no promo deduction) = GGR. iGaming taxable revenue = AGR (ngr). Newest month not yet in the monthly file is built from weekly summaries (split by day, marked ESTIMATE). Tax derived at 10% / 15%. |
| WY | Gaming Commission | OSB | <https://gaming.wyo.gov/revenue-reports/financial-reports/combined-wagering-activity-reports> | Monthly Combined Wagering Activity PDF on Google Drive, by operator | Wagers, cash + non-cash payouts, GGR, taxable GGR, tax | Promo = DERIVED (GGR - taxable GGR). |

## Automated, but may be delayed (regulator site blocks or fails the scheduled run) (2)

| State | Regulator | Products | Source | Format | Metrics | Notes |
|---|---|---|---|---|---|---|
| OH | Casino Control Commission (OCCC) | OSB, retail SB | <https://casinocontrol.ohio.gov/about/revenue-reports> | Monthly, Excel per year (sheet per month) by proprietor | Gross receipts (handle), winnings, voids, promotional, revenue, taxable revenue | Promos reported but NOT deductible. DELAYED: the Commission's site has returned 'not found' for every page since late 2026, so new months cannot be fetched; stored months are kept and the scraper retries every run. |
| TN | Sports Wagering Council (SWC) | OSB (online only) | <https://www.tn.gov/swac/reports.html> | Monthly PDF + CSV | Handle, privilege tax | Tax is 1.85% of HANDLE, so no GGR is published. DELAYED: the site blocks GitHub's servers, so the scheduled run cannot fetch it; new months arrive when the tracker is run from another machine. |

## Secondary source (regulator blocks downloads; Covers.com figures, online + retail combined) (6)

| State | Regulator | Products | Source | Format | Metrics | Notes |
|---|---|---|---|---|---|---|
| AZ | Department of Gaming | OSB, retail SB | <https://gaming.az.gov/resources/reports#current-adg-reports> | Monthly PDF (EW Website Revenue Report) | Gross wagers, payouts, free-bet deduction, adjusted gross receipts, privilege fee | Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; online + retail combined), labelled SECONDARY; official numbers entered in data/manual/az.csv replace them. |
| CO | Division of Gaming | OSB, retail SB | <https://sbg.colorado.gov/sports-betting-monthly-reports> | Monthly PDF summary | Wagers, GGR, free bets, net sports betting proceeds, tax | Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; online + retail combined), labelled SECONDARY; official numbers entered in data/manual/co.csv replace them. |
| KS | Kansas Lottery | OSB, retail SB | <https://www.kslottery.gov/publications/sports-monthly-detail-breakdown/> | Monthly PDF (summary + detail) | Settled wagers, promo deductions, net revenue, state share | Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; online + retail combined), labelled SECONDARY; official numbers entered in data/manual/ks.csv replace them. |
| KY | Horse Racing and Gaming Corp. | OSB, retail SB | <https://public.tableau.com/app/profile/khrc.sports.wagering/viz/SportsWageringMarketReport/SWStory> | Tableau Public dashboard | Handle, AGR, excise tax | Published only as a Tableau dashboard with downloads switched off by the publisher. Figures come from Covers.com's betting revenue tracker (compiled from these reports; online + retail combined), labelled SECONDARY; official numbers entered in data/manual/ky.csv replace them. |
| ME | Gambling Control Unit | OSB | <https://www.maine.gov/dps/gcu/sports-wagering/sports-wagering-revenue> | Monthly PDF per operator | Handle, GGR, promo, AGR | iGaming legalised 2026 but not launched as of Dec 2026. Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; online + retail combined), labelled SECONDARY; official numbers entered in data/manual/me.csv replace them. |
| MO | Gaming Commission | OSB, retail SB | <http://mgc.dps.mo.gov/SportsWagering/sw_financials/rb_SWFin_main.html> | Monthly PDF | Handle, promo credits, revenue, tax | Launched Dec 2025. Regulator's site refuses automated downloads (bot challenge / firewall). Figures come from Covers.com's betting revenue tracker (compiled from these reports; online + retail combined), labelled SECONDARY; official numbers entered in data/manual/mo.csv replace them. |

## Source identified, not automated yet (1)

| State | Regulator | Products | Source | Format | Metrics | Notes |
|---|---|---|---|---|---|---|
| NV | Gaming Control Board | OSB (mobile), retail SB | <https://www.gaming.nv.gov/about-us/gaming-revenue-information-gri/> | Monthly PDF | Mobile sports win (no handle) |  |

## No usable public data (7)

| State | Regulator | Products | Source | Format | Metrics | Notes |
|---|---|---|---|---|---|---|
| AR | DFA / Racing Commission | OSB, retail SB | <https://www.dfa.arkansas.gov/office/excise-tax-administration/miscellaneous-tax/casino-gaming-and-sports-wagering/> | Monthly PDF (tax only) | Casino gaming + sports wagering tax, combined | Left out: the state publishes only one monthly tax figure for casino gaming and sports wagering together, with no sports-only handle or revenue. |
| FL | Seminole Tribe (Hard Rock Bet) | OSB | - | - | - | Tribal compact; no public monthly figures. |
| ND | Tribal casinos | Retail SB | - | - | - | No public figures. |
| NE | Racing and Gaming Commission | Retail SB | <https://nrgc.nebraska.gov/> | Annual/limited | - | Retail only, limited reporting. |
| NM | Tribal casinos | Retail SB | - | - | - | No public figures. |
| WA | Tribal casinos | Retail SB | - | - | - | Tribal; no public figures. |
| WI | Tribal casinos | Retail SB | - | - | - | No public figures. |
