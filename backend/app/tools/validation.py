class ToolValidator:

    def validate(
        self,
        schema: dict,
        arguments: dict,
    ):

        required = schema.get(
            "required",
            [],
        )

        for field in required:

            if field not in arguments:

                raise ValueError(
                    f"Missing argument: {field}"
                )


tool_validator = ToolValidator()