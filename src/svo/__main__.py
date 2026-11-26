"""python -m svo [--rows 20000000] [--db svo.duckdb]"""
import argparse
import os
from pathlib import Path

from svo.bench import run
from svo.build import build, build_obt, table_sizes_mb
from svo.change import forgotten_rebuild, moved_store, rename_category


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=20_000_000)
    ap.add_argument("--db", default="svo.duckdb")
    args = ap.parse_args()
    con, info = build(Path(args.db), args.rows)
    print("== build", info)
    sizes = table_sizes_mb(con)
    star = sum(v for k, v in sizes.items() if k != "obt_sales")
    print(f"== storage (compressed): star {star:.1f} MB, obt {sizes['obt_sales']:.1f} MB  {sizes}")
    print(f"   database file {os.path.getsize(args.db) / 1048576:.1f} MB")
    print("\n== queries (median of 5, warm)")
    for r in run(con):
        print(f"{r['query']:48s} star {r['star_ms']:7.1f} ms  obt {r['obt_ms']:7.1f} ms  "
              f"obt {r['obt_speedup']:.2f}x  same answer: {r['same_answer']}")
    print("\n== changing a dimension")
    print("rename a category:", rename_category(con))
    print("move a store to another region:", moved_store(con))
    print("brand merged, OBT not rebuilt yet:", forgotten_rebuild(con))
    import time
    t = time.perf_counter()
    build_obt(con)
    print(f"rebuilding the whole OBT instead: {time.perf_counter() - t:.1f} s")
    con.close()


if __name__ == "__main__":
    main()
