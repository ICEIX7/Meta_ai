from app.plugins.models import PluginToolDefinition
from app.tools.base import Tool


class PluginTool(Tool):

    def __init__(
        self,
        definition: PluginToolDefinition,
        plugin_name: str,
    ):
        self.definition = definition
        self.plugin_name = plugin_name
        self.name = definition.name
        self.capability = definition.capability
        self.description = definition.description
        self.schema = definition.input_schema or {}

    async def execute(
        self,
        arguments: dict,
    ):

        if self.definition.kind == "static":
            return self.definition.response

        if self.definition.kind == "external":
            return {
                "plugin": self.plugin_name,
                "tool": self.name,
                "endpoint": self.definition.endpoint,
                "arguments": arguments,
            }

        raise ValueError(f"Unknown plugin tool kind: {self.definition.kind}")
