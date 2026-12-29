# US online revenue model (DKNG, FLUT, RSI)

Compares company GGR added up from state reports with the US revenue each company reports to the SEC, and estimates the current quarter.

Page (passcode, same as the state tracker): https://yager2.github.io/sports-volume/usrev-dcd0uqctkgth/

- `panel.py <data.json>`: company × quarter × product state GGR (needs a tracker data.json run with START_PERIOD=2022-01) → `data/state_implied*.csv`
- `data/reported.csv`: reported revenue, one row per line item, with the SEC filing URL
- `model.py`: backtest (revenue ÷ state GGR ratio), current-quarter fill using the Kalshi hold → `data/model.json`
- `build_page.py`: writes `docs/usrev-dcd0uqctkgth/` (index.html + data.enc.json, encrypted with the `NY_DASH_PASSWORD` secret; skipped without it). 

`refresh.py` runs the whole chain every hour in the state-gaming workflow: panel.py on the tracker's live data (2024 on; 2022–2023 kept from the committed history), model.py (so the current-quarter estimate follows new state reports and Kalshi hold), then build_page.py.
