from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from app.editor.service import editor_context_service
from app.runtime.workspaces import workspace_service

router = APIRouter()


class EditorSnapshot(BaseModel):
    session_id: str = Field(default="", max_length=100)
    workspace: str = Field(max_length=2000)
    path: str = Field(max_length=2000)
    content: str = Field(default="", max_length=128_000)
    metadata_only: bool = False
    dirty: bool = False
    language: str = Field(default="", max_length=80)
    version: int = Field(ge=0)
    cursor: dict = Field(default_factory=dict)
    selection: dict = Field(default_factory=dict)
    symbols: list = Field(default_factory=list, max_length=100)
    definitions: list = Field(default_factory=list, max_length=100)
    references: list = Field(default_factory=list, max_length=100)
    diagnostics: list = Field(default_factory=list, max_length=100)
    types: list = Field(default_factory=list, max_length=100)


class EditorSession(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)


def authenticated_session(data, token, operation):
    try:
        editor_context_service.authenticate(token)
        return operation(data.session_id)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/heartbeat")
def editor_heartbeat(data: EditorSession, x_niva_editor_token: str = Header(default="")):
    return authenticated_session(data, x_niva_editor_token, editor_context_service.heartbeat)


@router.post("/revoke")
def revoke_editor(data: EditorSession, x_niva_editor_token: str = Header(default="")):
    return authenticated_session(data, x_niva_editor_token, editor_context_service.revoke)


@router.get("/current")
def current_editor():
    return editor_context_service.metadata()


@router.post("/session")
def start_editor_session(x_niva_editor_token: str = Header(default="")):
    try:
        editor_context_service.authenticate(x_niva_editor_token)
        return editor_context_service.start_session()
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc


@router.post("/context")
def publish_editor(data: EditorSnapshot, x_niva_editor_token: str = Header(default="")):
    try:
        editor_context_service.authenticate(x_niva_editor_token)
        workspace = workspace_service.state().get("current")
        if not workspace:
            raise ValueError("Select the project in NIVA before sharing the editor")
        return editor_context_service.publish(data.model_dump(), workspace)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, str(exc)) from exc
