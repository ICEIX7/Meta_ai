from app.product.readiness import ProductReadinessService


def test_product_readiness_snapshot_contains_product_checks():
    snapshot = ProductReadinessService().snapshot()

    assert snapshot["score"] >= 0
    assert snapshot["stage"]
    assert snapshot["runtime"]["provider"]
    assert snapshot["checks"]
    assert snapshot["acceptance_verified"] is False
    assert snapshot["scope"] == "configuration_checklist_not_product_acceptance"
    assert all(item["status"] != "ready" for item in snapshot["checks"] if item["key"] in {"local_model", "cloud_model", "vision"})
    assert {item["key"] for item in snapshot["checks"]} >= {
        "backend",
        "vision",
        "browser_agent",
        "desktop_bridge",
        "streaming",
    }
