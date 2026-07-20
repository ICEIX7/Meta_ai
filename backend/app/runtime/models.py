from typing import Any

from pydantic import BaseModel, Field


class RuntimeModelInfo(BaseModel):
    provider: str
    model: str
    current: bool = False
    configured: bool = True
    local: bool = False
    notes: str | None = None
    capabilities: list[str] = Field(default_factory=list)
    vision: bool = False
    recommended_for: list[str] = Field(default_factory=list)


class RuntimeModelProfile(BaseModel):
    id: str
    label: str
    provider: str
    model: str
    current: bool = False
    configured: bool = True
    intent: str
    notes: str | None = None
    capabilities: list[str] = Field(default_factory=list)


class RuntimeModelsResponse(BaseModel):
    current: str
    models: list[RuntimeModelInfo]
    active_profile: str = "fast"
    profiles: list[RuntimeModelProfile] = Field(default_factory=list)


class RuntimeModelSelectRequest(BaseModel):
    provider: str
    model: str | None = None


class RuntimeModelSelectResponse(BaseModel):
    current: str
    models: list[RuntimeModelInfo]
    active_profile: str = "fast"
    profiles: list[RuntimeModelProfile] = Field(default_factory=list)


class RuntimeProfileSelectRequest(BaseModel):
    profile: str


class RuntimeModelHealthResponse(BaseModel):
    ok: bool
    provider: str
    model: str
    reachable: bool
    installed: bool | None = None
    latency_ms: int | None = None
    message: str
    recommended_profile: str = "fast"
    capabilities: list[str] = Field(default_factory=list)
    vision_ready: bool = False


class DesktopAppRequest(BaseModel):
    app: str
    approved: bool = False


class DesktopAppResponse(BaseModel):
    ok: bool = True
    action: str
    app: str
    message: str


class DesktopStateResponse(BaseModel):
    focused_app: str | None = None
    running_apps: list[str] = Field(default_factory=list)


class VoiceCommandRequest(BaseModel):
    transcript: str
    checkpoint: bool = True
    source: str = "web"


class VisionAnalyzeRequest(BaseModel):
    image_data: str | None = None
    gesture_hint: str | None = None
    source: str = "web-camera"


class VisionAnalyzeResponse(BaseModel):
    ok: bool = True
    source: str
    gesture: str
    summary: str
    analysis: str | None = None
    provider: str | None = None
    model: str | None = None
    safety: str
    frame: dict[str, Any] = Field(default_factory=dict)
    suggestions: list[str] = Field(default_factory=list)
