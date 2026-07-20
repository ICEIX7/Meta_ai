from app.tools.base import Tool


class ToolRuntime:

    async def execute(
        self,
        tool: Tool,
        arguments: dict,
    ):

        #
        # Step 1
        # Validate
        #
        self.validate(
            tool,
            arguments,
        )

        #
        # Step 2
        # Execute
        #
        return await tool.execute(
            arguments,
        )

    def validate(
        self,
        tool: Tool,
        arguments: dict,
    ):

        schema = tool.schema

        required = schema.get(
            "required",
            [],
        )

        for field in required:

            if field not in arguments:

                raise ValueError(
                    f"Missing argument: {field}"
                )


tool_runtime = ToolRuntime()