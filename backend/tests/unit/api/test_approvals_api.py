import pytest

from app.api import approvals as approvals_api
from app.approvals.models import ApprovalCreateRequest, ApprovalDecisionRequest
from app.executor.models import ExecutorResult, ExecutorStatus


@pytest.mark.asyncio
async def test_approved_action_is_dispatched_with_approval(monkeypatch):
    item = approvals_api.approval_service.create(ApprovalCreateRequest(
        title="Write code",
        description="Patch app.py",
        actions=[{"type": "coding.patch", "input": {"path": "app.py", "old": "1", "new": "2"}}],
    ))
    captured = []

    async def fake_dispatch(action):
        captured.append(action)
        return ExecutorResult(status=ExecutorStatus.SUCCESS, output="done")

    monkeypatch.setattr(approvals_api.executor_dispatcher, "dispatch", fake_dispatch)
    result = await approvals_api.decide_approval(item.id, ApprovalDecisionRequest(approved=True))

    assert result.status == "approved"
    assert captured[0].input["approved"] is True
    assert result.results[0]["status"] == "success"
