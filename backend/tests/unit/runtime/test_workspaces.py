import json

import pytest

from app.config.settings import settings
from app.runtime.workspaces import WorkspaceService


def test_select_workspace_requires_owner_approval(tmp_path):
    service = WorkspaceService(tmp_path / "workspaces.json")

    with pytest.raises(PermissionError):
        service.select(str(tmp_path), approved=False)


def test_select_workspace_rebinds_and_persists_recent_project(tmp_path, monkeypatch):
    project = tmp_path / "sample-project"
    project.mkdir()
    (project / ".git").mkdir()
    state_path = tmp_path / "workspaces.json"
    service = WorkspaceService(state_path)
    rebound = []
    previous = settings.project_workspace_path
    monkeypatch.setattr(service, "_rebind", lambda path: rebound.append(path))

    try:
        result = service.select(str(project), approved=True)
    finally:
        settings.project_workspace_path = previous

    assert result["current"] == str(project)
    assert result["project"]["name"] == "sample-project"
    assert result["project"]["git"] is True
    assert rebound == [project.resolve()]
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["current"] == str(project)
    assert saved["recent"][0]["path"] == str(project)


def test_state_restores_saved_workspace(tmp_path, monkeypatch):
    project = tmp_path / "restored-project"
    project.mkdir()
    state_path = tmp_path / "workspaces.json"
    state_path.write_text(json.dumps({"current": str(project), "recent": []}), encoding="utf-8")
    service = WorkspaceService(state_path)
    rebound = []
    previous = settings.project_workspace_path
    monkeypatch.setattr(service, "_rebind", lambda path: rebound.append(path))
    settings.project_workspace_path = ""

    try:
        result = service.state()
    finally:
        settings.project_workspace_path = previous

    assert result["current"] == str(project)
    assert result["projects"][0]["name"] == "restored-project"
    assert rebound == [project.resolve()]


def test_clear_project_persists_empty_selection_and_keeps_recent(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    state_path = tmp_path / "workspaces.json"
    service = WorkspaceService(state_path)
    monkeypatch.setattr(settings, "project_workspace_path", "")
    monkeypatch.setattr(service, "_rebind", lambda path: None)
    service.select(str(project), approved=True)
    cleared = service.select("", approved=True)
    assert cleared["current"] is None
    assert cleared["projects"][0]["path"] == str(project)
    monkeypatch.setattr(settings, "project_workspace_path", str(project))
    assert WorkspaceService(state_path).state()["current"] is None
    assert settings.project_workspace_path == ""
    assert service.select(str(project), approved=True)["current"] == str(project)


def test_clear_project_still_requires_approval(tmp_path):
    service = WorkspaceService(tmp_path / "workspaces.json")
    with pytest.raises(PermissionError):
        service.select("", approved=False)


def test_chat_bindings_are_independent_and_do_not_rebind_global_tools(tmp_path, monkeypatch):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir(); second.mkdir()
    service = WorkspaceService(tmp_path / "state.json")
    monkeypatch.setattr(service, "_rebind", lambda path: pytest.fail("Chat binding must not mutate tool workspace"))
    service.bind_chat("a", str(first), approved=True)
    service.bind_chat("b", str(second), approved=True)
    assert service.state("a")["current"] == str(first)
    assert service.state("b")["current"] == str(second)
    assert service.state("new")["current"] is None
    service.bind_chat("a", "", approved=True)
    assert service.state("a")["current"] is None
    assert service.state("b")["current"] == str(second)
    assert service.is_authorized(str(second))


def test_chat_binding_requires_owner_approval(tmp_path):
    service = WorkspaceService(tmp_path / "state.json")
    with pytest.raises(PermissionError):
        service.bind_chat("a", str(tmp_path))


def test_owner_default_project_is_reused_for_a_new_chat(tmp_path, monkeypatch):
    project = tmp_path / "default-project"
    project.mkdir()
    service = WorkspaceService(tmp_path / "state.json")
    monkeypatch.setattr(service, "_rebind", lambda path: None)
    service.bind_chat("default", str(project), approved=True)
    assert service.state("new-chat")["current"] == str(project)


def test_execution_cannot_use_another_chats_project(tmp_path, monkeypatch):
    from app.ai_os.service import AIOSService
    from app.runtime import workspaces
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir(); second.mkdir()
    service = WorkspaceService(tmp_path / "state.json")
    service.bind_chat("a", str(first), approved=True)
    service.bind_chat("b", str(second), approved=True)
    rebound = []
    monkeypatch.setattr(service, "_rebind", lambda path: rebound.append(path))
    monkeypatch.setattr(workspaces, "workspace_service", service)
    assert AIOSService._bind_requested_workspace({"request": {"context_task_id": "a", "project_workspace": str(second)}})
    assert not rebound
    assert AIOSService._bind_requested_workspace({"request": {"context_task_id": "a", "project_workspace": str(first)}}) is None
    assert rebound == [first]
