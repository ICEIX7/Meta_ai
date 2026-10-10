from app.approvals.models import ApprovalCreateRequest
from app.approvals.models import ApprovalItem


class ApprovalService:
    def __init__(self):
        self._items: list[ApprovalItem] = []

    def create(
        self,
        request: ApprovalCreateRequest,
    ) -> ApprovalItem:
        from app.executor.safety import run_scope
        scope = run_scope.get()
        item = ApprovalItem(
            title=request.title,
            description=request.description,
            actions=request.actions,
            source=request.source,
            workspace=scope.workspace if scope else "",
            editor_snapshot_id=scope.editor_snapshot_id if scope else "",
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
        if item.status != "pending":
            raise ValueError("Approval has already been resolved")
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
