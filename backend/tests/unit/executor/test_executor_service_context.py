from app.executor.context import ExecutionContext
from app.executor.service import ExecutorService


def test_executor_service_has_context():

    service = ExecutorService()

    assert isinstance(
        service.context,
        ExecutionContext,
    )