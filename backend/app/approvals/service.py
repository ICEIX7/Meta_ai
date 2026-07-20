from app.approvals.models import ApprovalCreateRequest
from app.approvals.models import ApprovalItem


class ApprovalService:
    def __init__(self):
        self._items: list[ApprovalItem] = []

    def create(
        self,
        request: ApprovalCreateRequest,
    ) -> ApprovalItem:
        item = ApprovalItem(
            title=request.title,
            description=request.description,
            actions=request.actions,
            source=request.source,
        )
        self._items.append(item)
        return item

    def list(
        self,
        include_resolved: bool = False,
    ) -> list[ApprovalItem]:
        if include_resolved:
            return list(self._items)

        return [
            item
            for item in self._items
            if item.status == "pending"
        ]

    def decide(
        self,
        approval_id: str,
        approved: bool,
    ) -> ApprovalItem:
        item = self._find(approval_id)
        item.status = "approved" if approved else "rejected"
        return item

    def _find(
        self,
        approval_id: str,
    ) -> ApprovalItem:
        for item in self._items:
            if item.id == approval_id:
                return item

        raise KeyError(f"Unknown approval id: {approval_id}")


approval_service = ApprovalService()
