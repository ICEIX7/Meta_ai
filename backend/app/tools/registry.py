class ToolRegistry:

    def __init__(self):
        self.tools = {}
        self.metadata_map = {}

    def register(
        self,
        tool,
        metadata=None,
    ):
        self.tools[tool.name] = tool
        if metadata:
            self.metadata_map[tool.name] = metadata

    def get(
        self,
        name,
    ):
        return self.tools.get(name)

    def metadata(
        self,
        name,
    ):
        return self.metadata_map.get(name)

    def capabilities(self):

        result = {}

        for tool in self.tools.values():

            if tool.capability not in result:
                result[tool.capability] = []

            result[tool.capability].append(tool.name)

        return result

    def catalog(self):
        """Registration is not a connectivity or authorization check."""
        result = []
        for name, tool in self.tools.items():
            schema = getattr(tool, "schema", {}) or {}
            actions = schema.get("properties", {}).get("action", {}).get("enum", [])
            result.append({
                "name": name, "capability": getattr(tool, "capability", ""),
                "description": getattr(tool, "description", ""),
                "input_schema": schema, "declared_actions": actions,
                "readiness": "registered_not_connection_verified",
                "authorization": "executor_policy_and_owner_approval_still_required",
                "verification": "inspect_action_postconditions_not_confidence",
            })
        return result


tool_registry = ToolRegistry()
