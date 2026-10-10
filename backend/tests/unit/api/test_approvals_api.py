import pytest
from fastapi import HTTPException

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
    trusted = []

    async def fake_dispatch(action, *, trusted_approval=False):
        captured.append(action)
        trusted.append(trusted_approval)
        return ExecutorResult(status=ExecutorStatus.SUCCESS, output="done")

    monkeypatch.setattr(approvals_api.executor_dispatcher, "dispatch", fake_dispatch)
    result = await approvals_api.decide_approval(item.id, ApprovalDecisionRequest(approved=True))

    assert result.status == "approved"
    assert captured[0].input["approved"] is True
    assert trusted == [True]
    assert result.results[0]["status"] == "success"


@pytest.mark.asyncio
@pytest.mark.parametrize("initial_decision", [True, False])
async def test_resolved_approval_cannot_execute_again(monkeypatch, initial_decision):
    item = approvals_api.approval_service.create(ApprovalCreateRequest(
        title="One-time approval", description="Run once", actions=[],
    ))
    await approvals_api.decide_approval(item.id, ApprovalDecisionRequest(approved=initial_decision))
    with pytest.raises(HTTPException) as exc:
        await approvals_api.decide_approval(item.id, ApprovalDecisionRequest(approved=True))
    assert exc.value.status_code == 409
    assert item.status == ("approved" if initial_decision else "rejected")


@pytest.mark.asyncio
async def test_project_approval_cannot_follow_workspace_switch(tmp_path, monkeypatch):
    from app.executor.safety import RunScope, run_scope
    from app.runtime.workspaces import workspace_service
    token = run_scope.set(RunScope("original", str(tmp_path)))
    try:
        item = approvals_api.approval_service.create(ApprovalCreateRequest(
            title="Bound project", description="Only original project", actions=[],
        ))
    finally:
        run_scope.reset(token)
    monkeypatch.setattr(workspace_service, "state", lambda: {"current": str(tmp_path / "other")})
    with pytest.raises(HTTPException) as error:
        await approvals_api.decide_approval(item.id, ApprovalDecisionRequest(approved=True))
    assert error.value.status_code == 409
    assert item.status == "pending"
