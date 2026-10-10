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

        schema = getattr(tool, "schema", {}) or {}

        required = schema.get(
            "required",
            [],
        )

        for field in required:

            if field not in arguments:

                raise ValueError(
                    f"Missing argument: {field}"
                )

        properties = schema.get("properties", {})
        for field, value in arguments.items():
            rule = properties.get(field)
            if not isinstance(rule, dict):
                continue
            if "const" in rule and value != rule["const"]:
                raise ValueError(f"Invalid value for {field}: expected {rule['const']}")
            if "enum" in rule and value not in rule["enum"]:
                raise ValueError(f"Invalid value for {field}: expected one of {rule['enum']}")
            expected = rule.get("type")
            valid = {
                "string": isinstance(value, str),
                "integer": isinstance(value, int) and not isinstance(value, bool),
                "number": isinstance(value, (int, float)) and not isinstance(value, bool),
                "boolean": isinstance(value, bool),
                "object": isinstance(value, dict),
                "array": isinstance(value, list),
            }.get(expected, True)
            if not valid:
                raise ValueError(f"Invalid type for {field}: expected {expected}")


tool_runtime = ToolRuntime()
