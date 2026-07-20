from fastapi import APIRouter
from fastapi import HTTPException

from app.approvals import approval_service
from app.approvals.models import ApprovalCreateRequest
from app.approvals.models import ApprovalDecisionRequest
from app.approvals.models import ApprovalItem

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
        return approval_service.decide(approval_id, data.approved)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
