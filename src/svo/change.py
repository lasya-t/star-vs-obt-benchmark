"""What it costs to change one dimension attribute in each model."""
from __future__ import annotations

import time


def rename_category(con, old: str = "Accessories", new: str = "Add-ons") -> dict:
    """A type 1 change: the business renames a product category."""
    t = time.perf_counter()
    star_rows = con.execute("UPDATE dim_product SET category = ? WHERE category = ?", [new, old]).fetchone()[0]
    star_s = time.perf_counter() - t
    t = time.perf_counter()
    obt_rows = con.execute("UPDATE obt_sales SET category = ? WHERE category = ?", [new, old]).fetchone()[0]
    obt_s = time.perf_counter() - t
    return {"star_rows_updated": star_rows, "star_ms": round(star_s * 1000, 2),
            "obt_rows_updated": obt_rows, "obt_ms": round(obt_s * 1000, 1)}


def moved_store(con, store_key: int = 7, new_region: str = "West") -> dict:
    """A store is reassigned to another region. In the star it's one row. In the OBT every sale of that
    store must be found by a natural attribute, since the OBT has no store key."""
    name = con.execute("SELECT store_name FROM dim_store WHERE store_key = ?", [store_key]).fetchone()[0]
    t = time.perf_counter()
    con.execute("UPDATE dim_store SET region = ? WHERE store_key = ?", [new_region, store_key])
    star_s = time.perf_counter() - t
    t = time.perf_counter()
    n = con.execute("UPDATE obt_sales SET region = ? WHERE store_name = ?", [new_region, name]).fetchone()[0]
    obt_s = time.perf_counter() - t
    return {"store": name, "star_ms": round(star_s * 1000, 2), "obt_rows_updated": n, "obt_ms": round(obt_s * 1000, 1)}


def forgotten_rebuild(con) -> dict:
    """If the OBT is only rebuilt nightly, a dimension fix during the day leaves the two models disagreeing."""
    con.execute("UPDATE dim_product SET brand = 'Samsung' WHERE brand = 'Motorola'")  # brand acquired
    star = con.execute("""SELECT count(*) FROM fact_sales f JOIN dim_product p USING (product_key)
                          WHERE p.brand = 'Motorola'""").fetchone()[0]
    obt = con.execute("SELECT count(*) FROM obt_sales WHERE brand = 'Motorola'").fetchone()[0]
    return {"star_rows_still_motorola": star, "obt_rows_still_motorola": obt}
