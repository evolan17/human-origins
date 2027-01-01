from test_catalog import client


def test_volumes():
    c = client()
    rows = c.get("library/reigns").json()
    assert len({r["name"] for r in rows}) == 16 and len(rows) == 17
    events = c.get("library/volumes").json()[0]["events"]
    assert events[0]["year"] == 1368 and events[-1]["year"] == 1644
    assert all(e["source"] and e["url"].startswith("https://") for e in events)
