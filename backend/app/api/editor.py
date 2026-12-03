from fastapi import APIRouter, Header, HTTPException
from pathlib import Path
from pydantic import BaseModel, Field

from app.editor.service import editor_context_service
from app.runtime.workspaces import workspace_service

router = APIRouter()


class WorkspaceObservation(BaseModel):
    workspace: str = Field(min_length=1, max_length=2000)


@router.post("/workspace")
def observe_workspace(data: WorkspaceObservation, x_niva_editor_token: str = Header(default="")):
    try:
        editor_context_service.authenticate(x_niva_editor_token)
        return editor_context_service.observe_workspace(data.workspace)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


class WorkActivity(BaseModel):
    project: str = Field(max_length=200)
    file: str = Field(max_length=2000)
    started_at: float = Field(ge=0, allow_inf_nan=False)
    active_minutes: int = Field(ge=0, le=1000000)
    open_minutes: int = Field(ge=0, le=1000000)
    focused: bool
    break_until: float = Field(ge=0, allow_inf_nan=False)
    dirty: bool
    errors: int = Field(ge=0, le=100000)
    git_available: bool
    changed_files: int | None = Field(default=None, ge=0, le=1000000)
    ahead: int | None = Field(default=None, ge=0, le=1000000)
    git_has_upstream: bool


class WorkActivityRequest(BaseModel):
    activity: WorkActivity | None = None


@router.post("/work-activity")
def publish_work_activity(data: WorkActivityRequest, x_niva_editor_token: str = Header(default="")):
    try:
        editor_context_service.authenticate(x_niva_editor_token)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    return editor_context_service.publish_work_activity(data.activity.model_dump() if data.activity else None)


@router.get("/work-activity")
def current_work_activity():
    return editor_context_service.current_work_activity()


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
        workspace = data.workspace
        payload = data.model_dump()
        if not workspace_service.is_authorized(workspace):
            folder = Path(workspace).expanduser().resolve()
            target = (folder / data.path).resolve()
            target.relative_to(folder)
            parent = next((path for path in list(folder.parents)[:8] if workspace_service.is_authorized(str(path))), None)
            if parent is None:
                raise ValueError("No authorized project association; open NIVA to discover this workspace first")
            workspace = str(parent)
            payload.update(workspace=workspace, path=target.relative_to(parent).as_posix())
        return editor_context_service.publish(payload, workspace)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, str(exc)) from exc
