import app.tools


def test_phase3_tools_registered():
    registry = app.tools.tool_registry

    assert registry.get("browser") is not None
    assert registry.get("filesystem") is not None
    assert registry.get("terminal") is not None
    assert registry.get("desktop") is not None
    assert registry.get("vscode") is not None
    assert registry.get("llm") is not None
    assert registry.get("project") is not None
    assert registry.get("project_agent") is not None

    capabilities = registry.capabilities()

    assert "desktop" in capabilities
    assert "vscode" in capabilities
    assert "llm" in capabilities
    assert "project_intelligence" in capabilities
    assert "project_management" in capabilities
