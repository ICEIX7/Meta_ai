from app.runtime.intelligence import IntelligenceStore


def test_intelligence_store_saves_workflows_and_graph(tmp_path):
    store = IntelligenceStore(tmp_path / "niva.sqlite3")
    workflow = store.save_workflow("Morning", [{"command": "brief me"}], "presence")
    assert store.workflows()[0]["id"] == workflow["id"]

    project = store.upsert_entity("NIVA", "project", {"status": "active"})
    person = store.upsert_entity("User", "person")
    edge = store.link(person["id"], "works_on", project["id"])
    graph = store.graph("NIVA")

    assert graph["entities"][0]["properties"]["status"] == "active"
    assert graph["edges"][0]["id"] == edge["id"]


def test_intelligence_store_suggests_repeated_workflow(tmp_path):
    store = IntelligenceStore(tmp_path / "niva.sqlite3")
    assert store.observe_pattern("open|youtube", "เปิด youtube")["should_suggest"] is False
    assert store.observe_pattern("open|youtube", "เปิด youtube")["should_suggest"] is False
    suggestion = store.observe_pattern("open|youtube", "เปิด youtube")
    assert suggestion["should_suggest"] is True
    assert suggestion["occurrences"] == 3
