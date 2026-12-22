# pipeline-saude

Running example for the book. It is a small data pipeline, mostly in Bash, that analyses
World Bank health indicators (life expectancy, measles immunization, physicians per 1,000 people).

## Layout

- `data/raw/` — fixed snapshot of World Bank data (2000–2023); see `data/ATTRIBUTION.md`
- `scripts/` — pipeline scripts

## Usage

```bash
bash scripts/summary.sh data/raw/SP.DYN.LE00.IN.csv
```

This prints the number of rows, entities (ISO3 codes), rows without an ISO3 code
(income-group aggregates), the year range and the number of missing values.

## Requirements

Bash and awk (tested with GNU bash 5.3 and mawk 1.3.4 on Linux).
