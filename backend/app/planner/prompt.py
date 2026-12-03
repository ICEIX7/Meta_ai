from pathlib import Path

from app.tools.registry import tool_registry


class PlannerPrompt:

    def __init__(
        self,
        registry=None,
    ):

        self.registry = registry

        self.path = (
            Path(__file__).parent.parent
            / "prompts"
            / "planner"
            / "system.txt"
        )
    def tools(self) -> str:

        if self.registry is None:
            return ""

        lines = []

        for metadata in self.registry.metadata_map.values():
            tool = self.registry.get(metadata.name)
            input_schema = getattr(tool, "schema", None) or metadata.input_schema
            lines.append(
                f"""Tool: {metadata.name}
        Capability: {metadata.capability}
        Description: {metadata.description}
        Input:
        {input_schema}
        Output:
        {metadata.output_schema}
        """
            )

        return "\n".join(lines)

    def system(self) -> str:

        return self.path.read_text(encoding="utf-8") + "\n" + (
            "Use only registered tools and their declared action schemas. Registration does not prove connectivity, credentials or owner permission. "
            "Never invent a Canva, document or editor action that is absent from the tool schemas. "
            "Plan observable verification after effects; a URL opened is not proof a document was created. "
            "Ask for missing task inputs and stop on missing capabilities or repeated failure rather than simulating success."
        )


planner_prompt = PlannerPrompt(registry=tool_registry)
