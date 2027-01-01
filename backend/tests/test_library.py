from test_catalog import client

from app.seed import seed


def test_concepts():
    seed()
    c = client()
    for question, slug in [
        ("谁关心贫苦百姓", "du-fu"),
        ("evolution", "charles-darwin"),
        ("谁曾有政见争执", "sima-guang"),
        ("movable typography", "bi-sheng"),
    ]:
        result = c.get("library/search", params={"q": question}).json()
        assert slug in {x["person"]["slug"] for x in result}
        assert all(x["claim"]["evidence"] for x in result)
        assert any(x["claim"]["english"] for x in result)
    assert c.get("library/search", params={"q": "不存在的飞船"}).json() == []


def test_relations():
    graph = client().get("library/relations").json()
    slugs = {n["id"]: n["slug"] for n in graph["nodes"]}
    assert {(slugs[e["source"]], slugs[e["target"]]) for e in graph["edges"]} == {
        ("su-zhe", "su-shi"),
        ("sima-guang", "wang-anshi"),
        ("zhang-juzheng", "qi-jiguang"),
    }
    assert all(e["claim"]["evidence"] for e in graph["edges"])


def test_works():
    c = client()
    assert len(c.get("library/works").json()) >= 10
    assert [
        w["author"] for w in c.get("library/works", params={"q": "STRUGGLE", "era": "19 世纪"}).json()
    ] == ["达尔文"]


def test_timeline_and_trace():
    c = client()
    graph = c.get("library/trace", params={"q": "风雨"}).json()
    assert {"du-fu", "su-shi"} <= {n["slug"] for n in graph["nodes"]}
    assert c.get("library/trace", params={"q": "深空飞船"}).json()["edges"] == []
    rows = c.get(
        "library/timeline?start=1800&end=1900&person=charles-darwin&person=abraham-lincoln"
    ).json()
    assert {r["claim"]["event_start"] for r in rows} == {1837, 1842, 1844, 1859, 1863}


def test_map():
    points = client().get("library/places").json()
    assert len(points) == 9
    assert all(
        abs(p["lat"]) <= 90 and abs(p["lon"]) <= 180 and p["record"]["claim"]["evidence"] for p in points
    )
