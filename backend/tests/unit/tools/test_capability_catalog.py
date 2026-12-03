from app.tools.registry import ToolRegistry
from app.executor.verifier import ToolResultVerifier


def test_catalog_never_claims_registered_connector_is_connected():
    class Tool:
        name = "browser"
        capability = "browser"
        description = "Browser"
        schema = {"properties": {"action": {"enum": ["inspect", "click"]}}}
    registry = ToolRegistry()
    registry.register(Tool())
    catalog = registry.catalog()
    assert catalog[0]["declared_actions"] == ["inspect", "click"]
    assert catalog[0]["readiness"] == "registered_not_connection_verified"


def test_claims_without_postconditions_fail_verification():
    verifier = ToolResultVerifier()
    for output in ["done", {"ok": True}, {"clicked": True, "error": "failed"}, {"clicked": True, "ok": False}]:
        assert verifier.verify("browser.click", output)["passed"] is False
    result = verifier.verify("browser.click", {"clicked": True})
    assert result["passed"] is True
    assert result["objective_complete"] is False
