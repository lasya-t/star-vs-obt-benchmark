# star-vs-obt-benchmark

The same 20 million sales rows in DuckDB, modelled two ways: a **star schema** (a fact table plus four
dimensions) and **one big table** (OBT) with every attribute copied onto every row. Both are compared on
storage, query speed, and what happens when a dimension attribute changes.

## Data

| Table | Rows | Notes |
|---|---|---|
| `fact_sales` | 20,000,000 | date, product, store and customer keys, plus quantity and amount |
| `dim_product` | 5,000 | category, brand, price |
| `dim_store` | 400 | city, region, format |
| `dim_customer` | 200,000 | loyalty tier, age band, account type |
| `dim_date` | 731 | 2023–2024 |
| `obt_sales` | 20,000,000 | the join of all of the above: 21 columns |

The data is generated with `hash()` so it's identical on every run. The tests check that every query gives
the same answer on both models.

## Results (`PYTHONPATH=src python -m svo`, DuckDB 2.0, 2 cores, warm, median of 5)

**Storage (compressed)**: star 205.8 MB, OBT 394.8 MB. Columnar dictionary compression keeps repeated
strings cheap, but the OBT is still **1.9×** the size.

**Queries**

| Query | Star | OBT | OBT faster by |
|---|---|---|---|
| revenue by category and month | 142.7 ms | 102.6 ms | 1.39× |
| Gold customers, weekends, phones, by region (4 joins) | 69.0 ms | 62.7 ms | 1.10× |
| top 10 brands at mall stores | 95.1 ms | 68.2 ms | 1.39× |
| distinct customers by account type (200k-row dimension) | 312.1 ms | 211.8 ms | 1.47× |
| revenue by date key (no join at all) | 56.7 ms | 38.2 ms | 1.48× |

**Changing a dimension**

| Change | Star | OBT |
|---|---|---|
| rename the category "Accessories" | 625 rows, 1.9 ms | 2,499,781 rows, 424 ms |
| move one store to another region | 1 row, 0.7 ms | 49,701 rows found by store name, 51 ms |
| brand "Motorola" merged into Samsung, OBT not rebuilt yet | correct right away | 1,999,911 rows still say Motorola |
| or rebuild the whole OBT | – | 11.3 s |

## What this shows

- **On a columnar engine the OBT is faster, but only modestly: 1.1–1.5×.** DuckDB's hash joins against small
  dimensions are cheap. The gap is largest with the 200k-row customer dimension, and smallest when the filters
  are selective enough that few rows reach the joins.
- **Part of that gap isn't about joins.** The no-join query is also 1.48× faster on the OBT (it groups by a
  date column instead of an integer key, over a table written in a different order). I haven't isolated the
  cause, so treat differences of tens of milliseconds as indicative, not as a law.
- **The star wins on change.** A type 1 fix costs one dimension row instead of millions of fact rows. The OBT
  also has no surrogate keys, so a change has to be applied by matching a natural attribute (a store name
  here), which breaks as soon as names aren't unique.
- **The OBT is a copy, and copies go stale.** Until it's rebuilt it disagrees with the star (2.0M rows on
  the old brand). History works the other way round too: the OBT freezes attributes at build time, which acts
  like type 2 by accident, but without validity dates, and it's lost on the next rebuild.

A common pattern follows from this: keep the star as the source of truth and build OBTs as disposable,
rebuildable extracts for specific dashboards.

## Run

```bash
pip install -r requirements.txt
PYTHONPATH=src python -m svo                 # ~1 minute, writes svo.duckdb (~600 MB)
PYTHONPATH=src python -m svo --rows 2000000  # quicker
pytest -q
```
