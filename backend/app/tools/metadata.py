from typing import Any

from pydantic import BaseModel


class ToolMetadata(BaseModel):

    name: str

    capability: str

    description: str

    input_schema: dict[str, Any] | None = None

    output_schema: dict[str, Any] | None = None

    examples: list[dict[str, Any]] | None = None
