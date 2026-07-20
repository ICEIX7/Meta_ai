from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.checkpoints.models import CheckpointStatus, ExecutionCheckpoint
from app.executor.models import ExecutorResult
from app.planner.models import Plan


class CheckpointStore:

    def __init__(
        self,
    ):
        self._checkpoints: dict[str, ExecutionCheckpoint] = {}

    def create(
        self,
        plan: Plan,
        metadata: dict | None = None,
    ) -> ExecutionCheckpoint:

        checkpoint = ExecutionCheckpoint(
            id=str(uuid4()),
            plan=plan,
            metadata=metadata or {},
        )

        self._checkpoints[checkpoint.id] = checkpoint

        return checkpoint

    def get(
        self,
        checkpoint_id: str,
    ) -> ExecutionCheckpoint | None:

        return self._checkpoints.get(checkpoint_id)

    def complete(
        self,
        checkpoint_id: str,
        results: list[ExecutorResult],
    ) -> ExecutionCheckpoint:

        return self._update(
            checkpoint_id,
            CheckpointStatus.COMPLETED,
            results,
        )

    def fail(
        self,
        checkpoint_id: str,
        results: list[ExecutorResult] | None = None,
    ) -> ExecutionCheckpoint:

        return self._update(
            checkpoint_id,
            CheckpointStatus.FAILED,
            results or [],
        )

    def list(
        self,
    ) -> list[ExecutionCheckpoint]:

        return list(self._checkpoints.values())

    def clear(
        self,
    ):

        self._checkpoints.clear()

    def _update(
        self,
        checkpoint_id: str,
        status: str,
        results: list[ExecutorResult],
    ) -> ExecutionCheckpoint:

        checkpoint = self._checkpoints[checkpoint_id]
        checkpoint.status = status
        checkpoint.results = results
        checkpoint.updated_at = datetime.now(UTC)

        return checkpoint


checkpoint_store = CheckpointStore()
