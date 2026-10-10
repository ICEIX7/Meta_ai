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


def test_intelligence_store_promotes_safe_learned_rule_after_verified_repetition(tmp_path):
    store = IntelligenceStore(tmp_path / "niva.sqlite3")
    actions = [{"type": "system.metrics", "input": {}, "requires_approval": False}]
    statuses = [
        store.upsert_learned_rule(
            trigger="เช็กเครื่อง", intent="system_query", actions=actions,
            risk="low", confidence=0.95,
        )["status"]
        for _ in range(5)
    ]

    assert statuses == ["candidate", "candidate", "pending_approval", "pending_approval", "pending_approval"]
    rule = store.learned_rules()[0]
    store.set_learned_rule_status(rule["id"], "active")
    assert store.find_active_learned_rule("เช็กเครื่อง")["actions"] == actions


def test_intelligence_store_never_auto_activates_high_risk_rule(tmp_path):
    store = IntelligenceStore(tmp_path / "niva.sqlite3")
    actions = [{"type": "browser.click", "input": {"text": "ส่ง"}, "requires_approval": True}]
    rule = None
    for _ in range(6):
        rule = store.upsert_learned_rule(
            trigger="กดส่ง", intent="browser_control", actions=actions,
            risk="high", confidence=0.99,
        )

    assert rule["status"] == "pending_approval"
    assert store.find_active_learned_rule("กดส่ง") is None
