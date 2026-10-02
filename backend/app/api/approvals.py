from fastapi import APIRouter
from fastapi import HTTPException

from app.approvals import approval_service
from app.approvals.models import ApprovalCreateRequest
from app.approvals.models import ApprovalDecisionRequest
from app.approvals.models import ApprovalItem
from app.executor.dispatcher import executor_dispatcher
from app.planner.models import Action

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
        item = approval_service.decide(approval_id, data.approved)
        if data.approved:
            item.results = []
            for raw_action in item.actions:
                payload = dict(raw_action)
                payload["input"] = {**dict(payload.get("input") or {}), "approved": True}
                result = await executor_dispatcher.dispatch(Action.model_validate(payload))
                item.results.append(result.model_dump(mode="json"))
                if result.status.value == "failed":
                    break
        return item
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
