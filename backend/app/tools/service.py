from app.tools.registry import ToolRegistry
from app.tools.validator import ToolValidator


class ToolService:

    def __init__(
        self,
        registry: ToolRegistry,
    ):
        self.registry = registry
        self.validator = ToolValidator()

    def validate(
        self,
        action,
    ):
        metadata = self.registry.metadata(
            action.type,
        )

        if metadata:
            self.validator.validate(
                metadata,
                action.input,
            )

        return metadata
