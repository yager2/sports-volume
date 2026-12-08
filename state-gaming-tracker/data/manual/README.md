# Manual entries

For states whose reports can't be downloaded automatically (New York: the
Gaming Commission site sits behind a Cloudflare bot check), type the numbers
into `<state>.csv` here. They are merged into the workbook on the next run.
A scraped number always takes priority over a manual one.

Columns (same as `data/states/*.csv`):

| column | allowed values |
|---|---|
| state | 2-letter code, e.g. `NY` |
| period | `YYYY-MM` |
| product | `osb`, `retail_sb`, `sb_total`, `igaming`, `igaming_slots`, `igaming_tables`, `igaming_poker` |
| operator | `TOTAL` for the statewide figure, or an operator name |
| metric | `handle`, `ggr`, `promo`, `ngr`, `tax` |
| value | dollars, no commas, e.g. `2214567890` |
| label | what the regulator calls it, e.g. `Gross Gaming Revenue` |
| source_url | the report you copied it from |

Example row (format only - not a real figure):

```
NY,2026-10,osb,TOTAL,handle,2500000000,Handle (sum of weekly reports),https://gaming.ny.gov/revenue-reports
```

## Operator mapping overrides

`data/operator_map_overrides.csv` maps an operator name, exactly as the regulator reports it,
to a brand and parent company. A row here wins over the rules in `tracker/operators.py`.
Columns: `state, reported_name, brand, parent, basis`. Use a parent name from the By Company
sheet (e.g. `DraftKings`, `Flutter (FanDuel)`) so it groups with the others.
