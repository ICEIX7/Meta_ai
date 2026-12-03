import pytest
from fastapi import HTTPException
from app.api import editor
from app.editor.service import EditorContextService


def test_activity_expires_and_can_be_revoked(monkeypatch, tmp_path):
    service = EditorContextService(tmp_path / "token")
    clock = [100.0]
    monkeypatch.setattr("app.editor.service.time.monotonic", lambda: clock[0])
    service.publish_work_activity({"project": "demo", "active_minutes": 12})
    assert service.current_work_activity()["project"] == "demo"
    clock[0] += 31
    assert not service.current_work_activity()["available"]
    service.publish_work_activity(None)
    assert not service.current_work_activity()["available"]


def test_work_activity_requires_editor_authentication(monkeypatch):
    def deny(token):
        raise PermissionError("invalid")
    monkeypatch.setattr(editor.editor_context_service, "authenticate", deny)
    with pytest.raises(HTTPException) as error:
        editor.publish_work_activity(editor.WorkActivityRequest(), "invalid")
    assert error.value.status_code == 403
