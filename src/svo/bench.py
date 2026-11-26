"""Run the same questions against the star schema and the OBT."""
from __future__ import annotations

import statistics
import time

QUERIES = {
    "revenue by category and month": (
        """SELECT p.category, d.year, d.month, sum(f.net_amount) FROM fact_sales f
           JOIN dim_product p USING (product_key) JOIN dim_date d USING (date_key) GROUP BY ALL""",
        """SELECT category, year, month, sum(net_amount) FROM obt_sales GROUP BY ALL"""),
    "gold customers, weekends, by region (4 joins)": (
        """SELECT s.region, sum(f.net_amount) FROM fact_sales f
           JOIN dim_customer c USING (customer_key) JOIN dim_date d USING (date_key)
           JOIN dim_store s USING (store_key) JOIN dim_product p USING (product_key)
           WHERE c.loyalty_tier = 'Gold' AND d.is_weekend AND d.year = 2024 AND p.category = 'Phones'
           GROUP BY ALL""",
        """SELECT region, sum(net_amount) FROM obt_sales
           WHERE loyalty_tier = 'Gold' AND is_weekend AND year = 2024 AND category = 'Phones' GROUP BY ALL"""),
    "top 10 brands at mall stores": (
        """SELECT p.brand, sum(f.net_amount) AS rev FROM fact_sales f
           JOIN dim_product p USING (product_key) JOIN dim_store s USING (store_key)
           WHERE s.store_format = 'Mall' GROUP BY 1 ORDER BY rev DESC LIMIT 10""",
        """SELECT brand, sum(net_amount) AS rev FROM obt_sales WHERE store_format = 'Mall'
           GROUP BY 1 ORDER BY rev DESC LIMIT 10"""),
    "distinct customers by account type": (
        """SELECT c.account_type, count(DISTINCT f.customer_key) FROM fact_sales f
           JOIN dim_customer c USING (customer_key) GROUP BY 1""",
        """SELECT account_type, count(DISTINCT customer_key) FROM obt_sales GROUP BY 1"""),
    "fact-only: revenue by date key": (
        """SELECT date_key, sum(net_amount) FROM fact_sales GROUP BY 1""",
        """SELECT full_date, sum(net_amount) FROM obt_sales GROUP BY 1"""),
}


def time_query(con, sql: str, runs: int = 5) -> float:
    con.execute(sql).fetchall()  # warm up
    times = []
    for _ in range(runs):
        t = time.perf_counter()
        con.execute(sql).fetchall()
        times.append(time.perf_counter() - t)
    return statistics.median(times) * 1000


def same_answer(con, star_sql: str, obt_sql: str) -> bool:
    """Both models must return the same measures (the key columns differ, e.g. date_key vs full_date)."""
    def measures(sql):
        return sorted(round(float(r[-1]), 2) for r in con.execute(sql).fetchall())
    return measures(star_sql) == measures(obt_sql)


def run(con) -> list[dict]:
    rows = []
    for name, (star, obt) in QUERIES.items():
        s, o = time_query(con, star), time_query(con, obt)
        rows.append({"query": name, "star_ms": round(s, 1), "obt_ms": round(o, 1),
                     "obt_speedup": round(s / o, 2), "same_answer": same_answer(con, star, obt)})
    return rows
