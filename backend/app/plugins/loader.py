import json
from pathlib import Path

from app.plugins.models import LoadedPlugin, PluginManifest


class PluginLoader:

    def load_file(
        self,
        path: Path | str,
    ) -> PluginManifest:

        data = json.loads(
            Path(path).read_text()
        )

        return PluginManifest.model_validate(data)

    def load_directory(
        self,
        path: Path | str,
    ) -> list[PluginManifest]:

        directory = Path(path)

        if not directory.exists():
            return []

        return [
            self.load_file(manifest_path)
            for manifest_path in sorted(directory.glob("*.json"))
        ]


plugin_loader = PluginLoader()
