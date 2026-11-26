import pytest

from svo.bench import QUERIES, same_answer
from svo.build import build, table_sizes_mb
from svo.change import forgotten_rebuild, moved_store, rename_category


@pytest.fixture
def con(tmp_path):
    c, _ = build(tmp_path / "t.duckdb", 200_000)
    yield c
    c.close()


def test_obt_has_one_row_per_fact(con):
    assert con.execute("SELECT count(*) FROM obt_sales").fetchone()[0] == 200_000


def test_every_query_gives_the_same_answer_on_both_models(con):
    for name, (star, obt) in QUERIES.items():
        assert same_answer(con, star, obt), name


def test_sizes_are_reported_for_all_tables(con):
    sizes = table_sizes_mb(con)
    assert {"fact_sales", "obt_sales", "dim_product"} <= set(sizes)


def test_category_rename_touches_few_rows_in_star_and_many_in_obt(con):
    r = rename_category(con)
    assert r["star_rows_updated"] == 625
    assert r["obt_rows_updated"] > 20_000
    assert con.execute("SELECT count(*) FROM obt_sales WHERE category = 'Accessories'").fetchone()[0] == 0


def test_store_move_finds_rows_by_name_in_obt(con):
    r = moved_store(con)
    region = con.execute("SELECT DISTINCT region FROM obt_sales WHERE store_name = ?", [r["store"]]).fetchall()
    assert region == [("West",)]


def test_obt_goes_stale_until_rebuilt(con):
    r = forgotten_rebuild(con)
    assert r["star_rows_still_motorola"] == 0 and r["obt_rows_still_motorola"] > 0
