# Y&T Paws Data Pipeline

A small ETL script for cleaning up booking export data from Y&T Paws
(the pet care business I run). The raw CSV has the usual mess you get
from a spreadsheet export — mixed date formats, `$` signs in the price
column, inconsistent capitalisation, a duplicate row, some blanks.

## What it does

1. **Extract** — read `data/raw_bookings.csv` as-is
2. **Clean**
   - strip whitespace, standardise status casing
   - parse `$65.00` style strings into numbers
   - parse three different date formats into one
   - drop the duplicate booking row
   - fill missing prices with the median for that service category
3. **Transform** — add a `month` column for the trend report
4. **Load** — write everything to `output/`:
   - `clean_bookings.csv`
   - `ytpaws_clean.db` (SQLite)
   - `monthly_revenue_summary.csv`
   - `category_revenue_summary.csv`

## Running it

```bash
pip install -r requirements.txt
python3 etl.py
```

```
raw rows in:  31
clean rows:   30
completed revenue: $1533.00
```

## Files

- `data/raw_bookings.csv` — the raw export
- `etl.py` — the pipeline
- `output/` — generated each run
