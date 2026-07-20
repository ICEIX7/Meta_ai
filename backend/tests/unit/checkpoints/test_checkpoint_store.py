from app.checkpoints.models import CheckpointStatus
from app.checkpoints.store import CheckpointStore
from app.executor.models import ExecutorResult, ExecutorStatus
from app.planner.models import Plan


def test_checkpoint_store_create_and_complete():
    store = CheckpointStore()
    checkpoint = store.create(
        Plan(
            goal="test",
            reasoning="",
        )
    )

    completed = store.complete(
        checkpoint.id,
        [
            ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output="ok",
            )
        ],
    )

    assert completed.status == CheckpointStatus.COMPLETED
    assert completed.results[0].output == "ok"
    assert store.get(checkpoint.id) == completed


def test_checkpoint_store_fail_and_list():
    store = CheckpointStore()
    checkpoint = store.create(
        Plan(
            goal="test",
            reasoning="",
        )
    )

    failed = store.fail(checkpoint.id)

    assert failed.status == CheckpointStatus.FAILED
    assert store.list() == [
        failed,
    ]
