# US online revenue model (DKNG, FLUT, RSI)

Compares company GGR added up from state reports with the US revenue each company reports to the SEC, and estimates the current quarter.

Page: https://yager2.github.io/sports-volume/us-revenue/

- `panel.py <data.json>`: company × quarter × product state GGR (needs a tracker data.json run with START_PERIOD=2022-01) → `data/state_implied*.csv`
- `data/reported.csv`: reported revenue, one row per line item, with the SEC filing URL
- `model.py`: backtest (revenue ÷ state GGR ratio), current-quarter fill using the Kalshi hold → `data/model.json`
- `build_page.py`: writes `docs/us-revenue/`
