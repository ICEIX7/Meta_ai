from app.context.task_bundle import task_bundle
from app.context.task_bundle import clean_application_contexts
from datetime import datetime, UTC


def test_document_sources_reject_stale_unknown_and_oversized_content():
    now = datetime(2026, 10, 15, 12, tzinfo=UTC)
    source = {"available": True, "appName": "TextEdit", "observedAt": now.isoformat(), "text": "x" * 20000}
    assert len(clean_application_contexts([source], now)[0]["text"]) == 12000
    assert clean_application_contexts([{**source, "appName": "1Password"}], now) == []
    assert clean_application_contexts([{**source, "observedAt": "2026-10-14T00:00:00Z"}], now) == []
    assert clean_application_contexts([{**source, "appName": "Blender"}], now)[0]["appName"] == "Blender"
    assert clean_application_contexts([{**source, "appName": "bad\nname"}], now) == []


def test_no_sources_without_sharing_permission():
    result = task_bundle({"url": "https://example.com", "context_task_id": "chat-1"})
    assert result["sources"] == []
    assert result["task_id"] == "chat-1"


def test_cross_app_link_requires_owner_and_does_not_claim_relevance():
    request = {"context_share_approved": True, "url": "https://example.com/oauth", "pageText": "OAuth reference",
               "editor_context": {"id": "resolved-1", "workspace": "/project", "path": "auth.py"}}
    assert task_bundle(request)["links"] == []
    result = task_bundle({**request, "link_page_to_editor_approved": True})
    assert len(result["sources"]) == 2
    assert result["links"][0]["relevance_verified"] is False
    assert result["permissions"] == "read_context_only"


def test_task_ids_and_sources_never_reuse_previous_task():
    first = task_bundle({"context_task_id": "a", "context_share_approved": True, "url": "https://example.com"})
    second = task_bundle({"context_task_id": "b", "context_share_approved": True})
    assert first["sources"]
    assert not second["sources"]
    assert second["task_id"] == "b"
