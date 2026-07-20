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


tool_registry = ToolRegistry()
