from app.executor.context import ExecutionContext
from app.executor.dispatcher import ExecutorDispatcher
from app.executor.executor import Executor

from app.planner.models import Plan


class ExecutorService:

    def __init__(self):

        self.context = ExecutionContext()

        self.dispatcher = ExecutorDispatcher()

        self.executor = Executor(
            self.dispatcher,
            context=self.context,
        )

    async def execute(
        self,
        plan: Plan,
        progress_callback=None,
    ):

        return await self.executor.execute(
            plan,
            progress_callback=progress_callback,
        )


executor_service = ExecutorService()
