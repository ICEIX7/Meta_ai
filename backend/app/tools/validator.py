class ToolValidator:

    def validate(
        self,
        metadata,
        data,
    ):

        if metadata.input_schema is None:
            return

        for field in metadata.input_schema:

            if field not in data:

                raise ValueError(f"Missing required field: {field}")
