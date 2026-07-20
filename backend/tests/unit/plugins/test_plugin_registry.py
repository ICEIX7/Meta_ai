import pytest

from app.plugins.models import PluginManifest, PluginToolDefinition
from app.plugins.registry import PluginRegistry
from app.tools.registry import ToolRegistry


@pytest.mark.asyncio
async def test_plugin_registry_registers_static_tool():
    tools = ToolRegistry()
    registry = PluginRegistry(
        registry=tools,
    )

    loaded = registry.register_manifest(
        PluginManifest(
            name="demo",
            version="1.0.0",
            tools=[
                PluginToolDefinition(
                    name="demo.echo",
                    capability="demo",
                    description="Echo",
                    response={
                        "ok": True,
                    },
                )
            ],
        )
    )

    tool = tools.get("demo.echo")

    assert loaded.tool_names == [
        "demo.echo",
    ]
    assert tools.metadata("demo.echo").description == "Echo"
    assert await tool.execute({}) == {
        "ok": True,
    }


@pytest.mark.asyncio
async def test_plugin_registry_registers_external_tool_descriptor():
    tools = ToolRegistry()
    registry = PluginRegistry(
        registry=tools,
    )

    registry.register_manifest(
        PluginManifest(
            name="remote",
            version="1.0.0",
            tools=[
                PluginToolDefinition(
                    name="remote.search",
                    capability="search",
                    description="Remote search",
                    kind="external",
                    endpoint="https://example.test/search",
                )
            ],
        )
    )

    result = await tools.get("remote.search").execute(
        {
            "q": "ai-os",
        }
    )

    assert result == {
        "plugin": "remote",
        "tool": "remote.search",
        "endpoint": "https://example.test/search",
        "arguments": {
            "q": "ai-os",
        },
    }


def test_plugin_registry_denies_unapproved_permissions():
    registry = PluginRegistry(
        registry=ToolRegistry(),
    )

    with pytest.raises(PermissionError):
        registry.register_manifest(
            PluginManifest(
                name="unsafe",
                version="1.0.0",
                permissions=[
                    "terminal",
                ],
            )
        )


def test_plugin_registry_allows_approved_permissions():
    registry = PluginRegistry(
        registry=ToolRegistry(),
        allowed_permissions={
            "browser",
        },
    )

    loaded = registry.register_manifest(
        PluginManifest(
            name="safe",
            version="1.0.0",
            permissions=[
                "browser",
            ],
        )
    )

    assert loaded.manifest.name == "safe"
