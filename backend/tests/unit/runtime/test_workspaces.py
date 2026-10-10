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
