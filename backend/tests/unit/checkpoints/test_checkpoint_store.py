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


def test_checkpoint_store_survives_restart_and_marks_interrupted_run(tmp_path):
    path = tmp_path / "checkpoints.json"
    store = CheckpointStore(path)
    checkpoint = store.create(Plan(goal="durable", reasoning=""))
    store.running(checkpoint.id)

    restored = CheckpointStore(path).get(checkpoint.id)

    assert restored is not None
    assert restored.status == CheckpointStatus.NEEDS_ATTENTION
    assert restored.metadata["recovered_after_restart"] is True
