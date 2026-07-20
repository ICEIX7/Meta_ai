from abc import ABC
from abc import abstractmethod

from app.planner.models import Plan


class Planner(ABC):

    @abstractmethod
    async def plan(
        self,
        message: str,
    ) -> Plan: ...
