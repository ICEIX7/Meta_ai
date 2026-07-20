from app.plugins.loader import PluginLoader, plugin_loader
from app.plugins.models import LoadedPlugin, PluginManifest
from app.plugins.tool import PluginTool
from app.tools.metadata import ToolMetadata
from app.tools.registry import ToolRegistry, tool_registry


class PluginRegistry:

    def __init__(
        self,
        registry: ToolRegistry | None = None,
        loader: PluginLoader | None = None,
        allowed_permissions: set[str] | None = None,
    ):
        self.registry = registry or tool_registry
        self.loader = loader or plugin_loader
        self.allowed_permissions = allowed_permissions or set()
        self.loaded: dict[str, LoadedPlugin] = {}

    def register_manifest(
        self,
        manifest: PluginManifest,
    ) -> LoadedPlugin:

        self._validate_permissions(manifest)

        tool_names: list[str] = []

        for definition in manifest.tools:
            tool = PluginTool(
                definition,
                manifest.name,
            )

            self.registry.register(
                tool,
                ToolMetadata(
                    name=definition.name,
                    capability=definition.capability,
                    description=definition.description,
                    input_schema=definition.input_schema,
                    output_schema=definition.output_schema,
                    examples=definition.examples,
                ),
            )

            tool_names.append(definition.name)

        loaded = LoadedPlugin(
            manifest=manifest,
            tool_names=tool_names,
        )

        self.loaded[manifest.name] = loaded

        return loaded

    def _validate_permissions(
        self,
        manifest: PluginManifest,
    ):

        requested = set(manifest.permissions)

        for tool in manifest.tools:
            requested.update(tool.permissions)

        denied = requested - self.allowed_permissions

        if denied:
            raise PermissionError(
                f"Plugin {manifest.name} requested denied permissions: {sorted(denied)}"
            )

    def load_directory(
        self,
        path,
    ) -> list[LoadedPlugin]:

        return [
            self.register_manifest(manifest)
            for manifest in self.loader.load_directory(path)
        ]

    def list(
        self,
    ) -> list[LoadedPlugin]:

        return list(self.loaded.values())


plugin_registry = PluginRegistry()
