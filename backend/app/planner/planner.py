from app.planner.models import Plan
from app.planner.service import planner_service


class Planner:

    async def plan(
        self,
        message: str,
    ) -> Plan:

        return await planner_service.plan(message)


planner = Planner()
