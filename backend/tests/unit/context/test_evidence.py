from datetime import datetime, UTC

from app.context.evidence import context_evidence


def test_context_requires_owner_approval():
    assert context_evidence({"desktop_context": {"available": True}})["observations"] == []


def test_old_and_last_window_are_not_current():
    now = datetime(2026, 10, 11, 1, 0, tzinfo=UTC)
    base = {"context_share_approved": True, "desktop_context": {
        "available": True, "appName": "Code", "observedAt": "2026-10-11T01:00:00Z", "isCurrent": True}}
    assert context_evidence(base, now)["observations"][0]["freshness"] == "current"
    for patch in [{"observedAt": "2026-10-10T01:00:00Z"}, {"isCurrent": False}, {"observedAt": "invalid"}]:
        request = {**base, "desktop_context": {**base["desktop_context"], **patch}}
        assert context_evidence(request, now)["observations"][0]["freshness"] == "stale_or_unverified"


def test_page_and_editor_have_explicit_coverage():
    request = {"context_share_approved": True, "url": "https://example.com", "editor_context": {
        "workspace": "/project", "path": "main.py", "dirty": True, "version": 3}}
    result = context_evidence(request)
    assert result["observations"][0]["content_level"] == "metadata_only"
    assert result["observations"][1]["dirty"] is True
