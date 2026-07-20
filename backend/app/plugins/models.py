from typing import Any, Literal

from pydantic import BaseModel, Field


class PluginToolDefinition(BaseModel):
    name: str
    capability: str
    description: str
    kind: Literal["static", "external"] = "static"
    input_schema: dict[str, Any] | None = None
    output_schema: dict[str, Any] | None = None
    examples: list[dict[str, Any]] | None = None
    response: Any = None
    endpoint: str | None = None
    permissions: list[str] = Field(default_factory=list)


class PluginManifest(BaseModel):
    name: str
    version: str
    description: str = ""
    tools: list[PluginToolDefinition] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)


class LoadedPlugin(BaseModel):
    manifest: PluginManifest
    tool_names: list[str] = Field(default_factory=list)
