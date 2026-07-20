from app.product.readiness import ProductReadinessService


def test_product_readiness_snapshot_contains_product_checks():
    snapshot = ProductReadinessService().snapshot()

    assert snapshot["score"] >= 0
    assert snapshot["stage"]
    assert snapshot["runtime"]["provider"]
    assert snapshot["checks"]
    assert {item["key"] for item in snapshot["checks"]} >= {
        "backend",
        "vision",
        "browser_agent",
        "desktop_bridge",
        "streaming",
    }
