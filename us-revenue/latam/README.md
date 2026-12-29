# Rush Street Interactive: Latin America revenue (Colombia, Mexico, Peru)

![chart](latam_chart.png)

## Files
- `history.csv`: quarterly LatAm revenue (10-Q segment "Latin America, including Mexico"), plus MAUs and ARPMAU from the earnings releases (8-K EX-99.1).
  - Q4s = 10-K full year (XBRL "Latin America And Mexico") minus the 10-Q nine months.
  - Full years: FY2021 35,498; FY2022 52,325 ([FY2022 10-K R49](https://www.sec.gov/Archives/edgar/data/1793659/000179365923000010/R49.htm)); FY2023 79,293 ([FY2023 10-K R46](https://www.sec.gov/Archives/edgar/data/1793659/000179365924000013/R46.htm)); FY2024 138,798 ([FY2024 10-K R46](https://www.sec.gov/Archives/edgar/data/1793659/000179365925000047/R46.htm)); FY2025 154,863 ([FY2025 10-K R45](https://www.sec.gov/Archives/edgar/data/1793659/000179365926000009/R45.htm)), all in $ thousands.
  - MAU/ARPMAU for 2022Q4 to 2023Q2 are backed out from the growth rates quoted a year later, so treat them as approximate.
- `soccer_luck.py` → `soccer_luck_monthly.csv`: a monthly bettor-luck index from [football-data.co.uk](https://www.football-data.co.uk/) results and closing odds (Liga MX plus the EPL, LaLiga, Serie A, Bundesliga and Ligue 1). It has two measures:
  - `fav_edge`: favourite win rate minus the rate the odds implied.
  - `sim_hold`: hold on a favourite-heavy book at fair odds.
- `latam_model.py` → `latam_model.json`: a one-quarter-ahead backtest and the next-quarter estimate.

## What the backtest says (2023Q1–2026Q3, forecasts use only what was known before each print)
| Rule | Avg miss | Bias | Excl. the two tax-switch quarters |
|---|---|---|---|
| Last quarter | 13.8% | −11% | 11.8% |
| Users × revenue per user (seasonal user growth, ARPMAU adjusted for soccer luck) | 17.3% | −3% | 16.3% |
| Average of the two (used) | 13.9% | −7% | 12.1% |

- Revenue = MAUs × ARPMAU × 3, to within about 2% every quarter. So the forecast reduces to two numbers: how many users, and how much each is worth.
- Soccer results do move revenue per user, but only weakly: roughly +2.4% ARPMAU per 1 point of "book luck", with a within-regime correlation of 0.41. At the revenue level it did not improve forecasts. One quarter averages out many results, and the leagues Colombians bet on most (Liga BetPlay, Libertadores) are not in the free data.
- The big misses are policy, not sport:
  - 2025: Colombia's 19% VAT on deposits. RSI absorbed it with bonusing, and ARPMAU fell from $39 to $27.
  - 2026Q1: the VAT was struck down and a 16% GGR tax took its place. RSI cut bonusing, and ARPMAU jumped to $54.
  - Watch Colombia tax news and RSI's bonusing commentary first.

## Q4 2026 estimate
~$113M (range $100–127M). The two inputs:
- Last quarter: $106.5M.
- Users × revenue per user: $120M. This uses about 720k MAUs (the median Q4 seasonal lift) × $55.5 ARPMAU. The ARPMAU is Q3's $58 cut by 4% because Q4 soccer results so far have favoured bettors.

## Monthly data that exists, and what is missing
- **Colombia (Coljuegos):** online royalties are reported in press releases, not as a dataset. Examples: Jan–Aug 2026 online COP 473,023M; July 2026 internet games COP 659,302M ([Sigma](https://sigma.world/es/news/recaudo-coljuegos-2026-apuestas-mundial/), [Focus GN](https://focusgn.com/latinoamerica/coljuegos-recaudacion-salud-colombia)). The open-data set [88hz-j8r8](https://www.datos.gov.co/resource/88hz-j8r8.json) lists the 16 licensed sites only, with no revenue.
- **Peru (MINCETUR):** a cumulative panel. Online tax was S/475M through 31 Oct 2026 ([Focus GN](https://focusgn.com/latinoamerica/peru-recaudacion-juego-online)). Collection began Feb 2025, so there is little history.
- **Mexico:** no public online-gaming revenue series was found. The SHCP site did not respond.
- **Not used:** web-traffic panels (Similarweb etc.), because they sit behind paywalls and bot protection.
