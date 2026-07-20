from abc import ABC
from abc import abstractmethod

from app.contracts.response import AgentResponse
from app.planner.models import Plan


class Executor(ABC):

    @abstractmethod
    async def execute(
        self,
        plan: Plan,
    ) -> AgentResponse: ...
