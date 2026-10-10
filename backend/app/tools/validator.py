class ToolValidator:

    def validate(
        self,
        metadata,
        data,
    ):

        if metadata.input_schema is None:
            return

        schema = metadata.input_schema
        required = schema.get("required", []) if schema.get("type") == "object" else schema.keys()

        for field in required:

            if field not in data:

                raise ValueError(f"Missing required field: {field}")

        if schema.get("type") != "object":
            return
        properties = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            unknown = set(data) - set(properties)
            if unknown:
                raise ValueError(f"Unknown fields: {sorted(unknown)}")
