from app.capability.models import CapabilityMatch
from app.capability.registry import CapabilityRegistry, capability_registry
from app.planner.models import Task


class CapabilityEngine:

    def __init__(
        self,
        registry: CapabilityRegistry | None = None,
    ):
        self.registry = registry or capability_registry

    def match_task(
        self,
        task: Task,
    ) -> CapabilityMatch:

        capability = self.registry.get(task.capability)

        if capability is None:
            return CapabilityMatch(
                capability=task.capability,
                tools=[],
                matched=False,
            )

        return CapabilityMatch(
            capability=capability.name,
            tools=capability.tools,
            matched=True,
        )


capability_engine = CapabilityEngine()
