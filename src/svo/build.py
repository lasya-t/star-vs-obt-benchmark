"""Build the same sales data twice in DuckDB: a star schema and one big table (OBT)."""
from __future__ import annotations

import time
from pathlib import Path

import duckdb


def build_star(con, fact_rows: int) -> None:
    con.execute("""
        CREATE OR REPLACE TABLE dim_product AS
        SELECT i AS product_key, 'SKU-' || lpad(i::text, 5, '0') AS sku,
               'Product ' || i AS product_name,
               (['Phones','Cases','Audio','Chargers','Wearables','Tablets','Accessories','Plans'])[1 + i % 8] AS category,
               (['Samsung','Apple','Google','Spigen','Anker','Beats','OtterBox','Zagg','Motorola','OnePlus'])[1 + (i * 7) % 10] AS brand,
               round(5 + (i * 37) % 1200, 2) AS list_price
        FROM range(1, 5001) t(i);

        CREATE OR REPLACE TABLE dim_store AS
        SELECT i AS store_key, 'Store ' || i AS store_name,
               (['Philadelphia','Pittsburgh','Newark','Trenton','Wilmington','Baltimore','Allentown','Camden'])[1 + i % 8] AS city,
               (['East','South','North','West'])[1 + i % 4] AS region,
               (['Mall','Street','Kiosk'])[1 + i % 3] AS store_format
        FROM range(1, 401) t(i);

        CREATE OR REPLACE TABLE dim_customer AS
        SELECT i AS customer_key, (['Basic','Silver','Gold','Platinum'])[1 + (i * 13) % 4] AS loyalty_tier,
               (['18-24','25-34','35-44','45-54','55+'])[1 + (i * 7) % 5] AS age_band,
               (['prepaid','postpaid'])[1 + i % 2] AS account_type
        FROM range(1, 200001) t(i);

        CREATE OR REPLACE TABLE dim_date AS
        SELECT CAST(strftime(d, '%Y%m%d') AS INT) AS date_key, CAST(d AS DATE) AS full_date,
               year(d) AS year, month(d) AS month, monthname(d) AS month_name, dayname(d) AS day_name,
               dayofweek(d) IN (0, 6) AS is_weekend
        FROM range(DATE '2023-01-01', DATE '2025-01-01', INTERVAL 1 DAY) t(d);
    """)
    con.execute(f"""
        CREATE OR REPLACE TABLE fact_sales AS
        SELECT CAST(strftime(DATE '2023-01-01' + CAST(hash(i) % 731 AS INT), '%Y%m%d') AS INT) AS date_key,
               1 + CAST(hash(i * 3) % 5000 AS INT) AS product_key,
               1 + CAST(hash(i * 5) % 400 AS INT) AS store_key,
               1 + CAST(hash(i * 7) % 200000 AS INT) AS customer_key,
               1 + CAST(hash(i * 11) % 3 AS INT) AS quantity,
               round((hash(i * 13) % 50000) / 100.0, 2) AS net_amount
        FROM range({fact_rows}) t(i)
    """)


def build_obt(con) -> None:
    """Every dimension attribute copied onto every fact row, frozen at build time."""
    con.execute("""
        CREATE OR REPLACE TABLE obt_sales AS
        SELECT d.full_date, d.year, d.month, d.month_name, d.day_name, d.is_weekend,
               p.sku, p.product_name, p.category, p.brand, p.list_price,
               s.store_name, s.city, s.region, s.store_format,
               c.customer_key, c.loyalty_tier, c.age_band, c.account_type,
               f.quantity, f.net_amount
        FROM fact_sales f
        JOIN dim_date d USING (date_key) JOIN dim_product p USING (product_key)
        JOIN dim_store s USING (store_key) JOIN dim_customer c USING (customer_key)
    """)


def build(path: Path, fact_rows: int, threads: int | None = None) -> tuple[duckdb.DuckDBPyConnection, dict]:
    path.unlink(missing_ok=True)
    con = duckdb.connect(str(path))
    con.execute("SET enable_progress_bar = false")
    if threads:
        con.execute(f"SET threads = {threads}")
    t = time.perf_counter()
    build_star(con, fact_rows)
    star_s = time.perf_counter() - t
    t = time.perf_counter()
    build_obt(con)
    obt_s = time.perf_counter() - t
    con.execute("CHECKPOINT")
    return con, {"fact_rows": fact_rows, "build_star_s": round(star_s, 2), "build_obt_from_star_s": round(obt_s, 2)}


def table_sizes_mb(con) -> dict:
    """Compressed on-disk size per table, from DuckDB's storage info (block count x block size)."""
    out = {}
    for (t,) in con.execute("SELECT table_name FROM duckdb_tables() ORDER BY 1").fetchall():
        blocks = con.execute(f"SELECT count(DISTINCT block_id) FROM pragma_storage_info('{t}') "
                             "WHERE block_id IS NOT NULL").fetchone()[0]
        out[t] = round(blocks * 262144 / 1048576, 1)
    return out
