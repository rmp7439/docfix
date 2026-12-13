import pytest
from sample_plan import select
def population():
    return {f"private-{i}":(100_000 if i%2 else 2_000_000,"application/pdf" if i%3 else "image/jpeg") for i in range(60)}
def test_order_independent():
    p=population()
    assert select(p,30,42)==select(dict(reversed(list(p.items()))),30,42)
def test_strata_and_privacy():
    m,r=select(population(),30)
    assert len(m)==30 and len({x["object_path"] for x in m})==30
    assert len(r["strata"])==4
    assert all(x["sample_objects"]>0 for x in r["strata"])
    assert "private-" not in str(r)
def test_all_small_population():
    p={"a":(1,"application/pdf"),"b":(2,"image/jpeg")}
    assert select(p,30)[1]["selected"]==2
def test_insufficient_limit():
    with pytest.raises(ValueError):select(population(),1)
def test_no_population():
    with pytest.raises(ValueError):select({})
