# Retail Inventory ETL Pipeline

A portfolio project using synthetic ERP-style data to answer an operational question: which products at which sites are below their reorder thresholds, and what recent demand and inventory value provide context?

## Run locally (Windows PowerShell)

Install Python 3.10+ and open a terminal in this folder.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe pipeline.py --engine duckdb
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

SQLite fallback (no DuckDB dependency): install `pandas` and `openpyxl`, then run `py pipeline.py --engine sqlite`. The included example outputs were generated with SQLite. SQLite fallback (no DuckDB dependency): install `pandas` and `openpyxl`, then run `py pipeline.py --engine sqlite`.

The DuckDB pipeline was successfully executed and verified on Windows using Python 3.15 and DuckDB 2.0.1. All three SQLite-based automated tests passed. Verify DuckDB locally before claiming experience with it.

## Architecture

CSV product master + Excel inventory snapshots + CSV order lines -> Python/pandas transformation -> relational SQL database -> stock risk and data quality CSV reports.

| Table | Grain / key | Source |
|---|---|---|
| products | one row per normalized SKU | products.csv |
| sites | one row per site | accepted inventory and orders |
| inventory | SKU, site, snapshot date | inventory.xlsx |
| orders | order ID, line ID | orders.csv |

Products and sites have one-to-many relationships to inventory and orders. Foreign keys protect referential integrity. The pipeline rebuilds a snapshot database on each successful run instead of appending duplicate data. It is a batch full-refresh demo, not an incremental production system.

## Data quality and lineage

- SKU: uppercase and remove non-alphanumeric characters; this assumes punctuation is not meaningful in the synthetic product master. Conflicting normalized keys stop the pipeline.
- Site: trim whitespace and uppercase.
- Dates: accept ISO and US month/day/year only; reject malformed dates.
- Units: convert CASE to EA using the product-specific pack size; reject unknown units, fractional quantities and negative quantities (returns are outside scope).
- Identical normalized business-key duplicates are rejected and logged; conflicting duplicates halt processing instead of choosing an arbitrary winner.
- Unknown SKUs and missing order keys are rejected. Sites are derived from the accepted facts, not an independent site master.
- Each accepted fact and product retains source filename and row number (header is row 1). Rejected rows retain their original values and reason in the quality report. In production, restrict access to such logs because source rows may contain sensitive information.

## Analysis

`sql/stock_risk.sql` uses a window function to select the latest inventory snapshot per SKU/site, joins product master data, aggregates sales from November 1 through the snapshot date, and calculates reorder gaps and inventory value. The analysis period is deliberately fixed to match the sample data. A reorder gap is a threshold shortfall, not a forecast or purchase recommendation. Missing inventory snapshots are not inferred to be zero.

Expected sample result: 3 products, 2 sites, 4 inventory rows, 3 order lines and 7 rejected input rows. Three of the four stocked SKU/site pairs fall below reorder thresholds, totaling 41 units of threshold shortfall. AB101 at SOUTH has the largest gap (25 units). EF303 at SOUTH has 30 units of November demand and 10 units on hand.

## Files

- `pipeline.py`: extraction, transformation, validation, loading and report export
- `data/`: small synthetic input fixtures, including intentional errors
- `sql/`: schema and business query
- `tests/`: normalization, expected transformed rows and repeatability checks
- `output/`: example SQLite database, analysis and quality reports, run summary

## Next steps / limitations

The inputs are synthetic, not actual SAP/NetSuite exports. No production scale, orchestration, incremental loads, currency conversions, or live client integrations are demonstrated. Pandas reads the files into memory; larger datasets would need chunking or database-native ingestion. Extend the tests to cover conflicting keys and schema drift, add an independent site master, parameterize the reporting window, and expand automated test coverage to include DuckDB.
This starter was developed with AI assistance. Review, run, modify and explain the implementation yourself before presenting it as a portfolio project.
