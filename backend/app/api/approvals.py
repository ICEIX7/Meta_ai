from fastapi import APIRouter
from fastapi import HTTPException

from app.approvals import approval_service
from app.approvals.models import ApprovalCreateRequest
from app.approvals.models import ApprovalDecisionRequest
from app.approvals.models import ApprovalItem
from app.executor.dispatcher import executor_dispatcher
from app.planner.models import Action
from app.rules.learner import rule_learner

router = APIRouter()


@router.get(
    "",
    response_model=list[ApprovalItem],
)
async def list_approvals(
    include_resolved: bool = False,
):
    return approval_service.list(include_resolved=include_resolved)


@router.post(
    "",
    response_model=ApprovalItem,
)
async def create_approval(
    data: ApprovalCreateRequest,
):
    return approval_service.create(data)


@router.post(
    "/{approval_id}/decision",
    response_model=ApprovalItem,
)
async def decide_approval(
    approval_id: str,
    data: ApprovalDecisionRequest,
):
    try:
        item = approval_service._find(approval_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    from app.ai_os.service import ai_os_service
    async with ai_os_service._project_command_lock:
        return await _scoped_decision(approval_id, data, item)


async def _scoped_decision(approval_id, data, item):
    from app.executor.safety import RunScope, run_scope
    from app.runtime.workspaces import workspace_service
    if data.approved and item.workspace and not workspace_service.is_authorized(item.workspace):
        raise HTTPException(409, "Approval project changed; return to the original project or request a new plan")
    if data.approved and item.workspace:
        from pathlib import Path
        workspace_service._rebind(Path(item.workspace).resolve())
    token = run_scope.set(RunScope(f"approval:{approval_id}", item.workspace, editor_snapshot_id=item.editor_snapshot_id))
    try:
        return await _decide_approval(approval_id, data)
    finally:
        run_scope.reset(token)


async def _decide_approval(approval_id, data):
    try:
        item = approval_service.decide(approval_id, data.approved)
        if data.approved:
            item.results = []
            for raw_action in item.actions:
                payload = dict(raw_action)
                if payload.get("type") == "rule.activate":
                    learned = rule_learner.decide(str((payload.get("input") or {}).get("rule_id")), True)
                    item.results.append({"status": "success", "output": learned})
                    continue
                payload["input"] = {**dict(payload.get("input") or {}), "approved": True}
                result = await executor_dispatcher.dispatch(
                    Action.model_validate(payload), trusted_approval=True,
                )
                item.results.append(result.model_dump(mode="json"))
                if result.status.value == "failed":
                    break
        if not data.approved and item.source == "rule_learner":
            for raw_action in item.actions:
                if raw_action.get("type") == "rule.activate":
                    rule_learner.decide(str((raw_action.get("input") or {}).get("rule_id")), False)
        return item
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
