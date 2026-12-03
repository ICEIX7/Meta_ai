from typing import Any, Literal

from pydantic import BaseModel, Field


IntentType = Literal[
    "open_url",
    "browser_search",
    "browser_analyze",
    "browser_control",
    "biometric_enroll",
    "desktop_app",
    "medical_reference",
    "spreadsheet_edit",
    "presentation_task",
    "coding_task",
    "voice_command",
    "vision_command",
    "remember",
    "conversation_control",
    "weather_query",
    "traffic_query",
    "system_query",
    "time_query",
    "question",
    "unknown",
]


class IntentAction(BaseModel):
    type: str
    input: dict[str, Any] = Field(default_factory=dict)
    requires_approval: bool = False


class RoutedIntent(BaseModel):
    intent: IntentType
    confidence: float = 0.0
    target: str | None = None
    reasoning: str
    actions: list[IntentAction] = Field(default_factory=list)
    should_use_llm: bool = True
    memory_tags: list[str] = Field(default_factory=list)
    matched_rule: str | None = None
    rule_priority: int | None = None
