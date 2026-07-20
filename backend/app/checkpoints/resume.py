from app.checkpoints.models import CheckpointStatus, ExecutionCheckpoint
from app.checkpoints.store import CheckpointStore, checkpoint_store
from app.executor.service import ExecutorService, executor_service


class ResumeService:

    def __init__(
        self,
        store: CheckpointStore | None = None,
        executor: ExecutorService | None = None,
    ):
        self.store = store or checkpoint_store
        self.executor = executor or executor_service

    async def resume(
        self,
        checkpoint_id: str,
    ) -> ExecutionCheckpoint:

        checkpoint = self.store.get(checkpoint_id)

        if checkpoint is None:
            raise KeyError(checkpoint_id)

        if checkpoint.status == CheckpointStatus.COMPLETED:
            return checkpoint

        try:
            results = await self.executor.execute(checkpoint.plan)
        except Exception:
            return self.store.fail(checkpoint.id)

        return self.store.complete(
            checkpoint.id,
            results,
        )


resume_service = ResumeService()
