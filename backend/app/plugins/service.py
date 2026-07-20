from app.plugins.registry import PluginRegistry, plugin_registry


class PluginService:

    def __init__(
        self,
        registry: PluginRegistry | None = None,
    ):
        self.registry = registry or plugin_registry

    def load_directory(
        self,
        path,
    ):

        return self.registry.load_directory(path)

    def loaded(
        self,
    ):

        return self.registry.list()


plugin_service = PluginService()
