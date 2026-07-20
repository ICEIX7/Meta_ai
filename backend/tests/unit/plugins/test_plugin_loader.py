import json

from app.plugins.loader import PluginLoader


def test_plugin_loader_loads_manifest_file(tmp_path):
    manifest_path = tmp_path / "demo.json"
    manifest_path.write_text(
        json.dumps(
            {
                "name": "demo",
                "version": "1.0.0",
                "description": "Demo plugin",
                "tools": [
                    {
                        "name": "demo.echo",
                        "capability": "demo",
                        "description": "Echo tool",
                        "response": {
                            "ok": True,
                        },
                    }
                ],
            }
        )
    )

    manifest = PluginLoader().load_file(manifest_path)

    assert manifest.name == "demo"
    assert manifest.tools[0].name == "demo.echo"


def test_plugin_loader_loads_directory(tmp_path):
    (tmp_path / "one.json").write_text(
        json.dumps(
            {
                "name": "one",
                "version": "1.0.0",
            }
        )
    )
    (tmp_path / "two.json").write_text(
        json.dumps(
            {
                "name": "two",
                "version": "1.0.0",
            }
        )
    )

    manifests = PluginLoader().load_directory(tmp_path)

    assert [manifest.name for manifest in manifests] == [
        "one",
        "two",
    ]
