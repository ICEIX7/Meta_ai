from app.capability.models import Capability
from app.tools.registry import ToolRegistry, tool_registry


class CapabilityRegistry:

    def __init__(
        self,
        registry: ToolRegistry | None = None,
    ):
        self.registry = registry or tool_registry

    def list(
        self,
    ) -> list[Capability]:

        capabilities = self.registry.capabilities()

        return [
            Capability(
                name=name,
                tools=tools,
            )
            for name, tools in sorted(capabilities.items())
        ]

    def get(
        self,
        name: str,
    ) -> Capability | None:

        capabilities = self.registry.capabilities()

        tools = capabilities.get(name)

        if tools is None:
            return None

        return Capability(
            name=name,
            tools=tools,
        )


capability_registry = CapabilityRegistry()
