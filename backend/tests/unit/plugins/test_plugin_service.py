import json

from app.plugins.registry import PluginRegistry
from app.plugins.service import PluginService
from app.tools.registry import ToolRegistry


def test_plugin_service_loads_directory(tmp_path):
    (tmp_path / "demo.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "version": "1.0.0",
                "tools": [
                    {
                        "name": "demo.echo",
                        "capability": "demo",
                        "description": "Echo",
                        "response": "ok",
                    }
                ],
            }
        )
    )

    service = PluginService(
        PluginRegistry(
            registry=ToolRegistry(),
        )
    )

    loaded = service.load_directory(tmp_path)

    assert loaded[0].manifest.name == "demo"
    assert service.loaded()[0].tool_names == [
        "demo.echo",
    ]
