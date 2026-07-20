from app.planner.dynamic import DynamicPlanner, dynamic_planner
from app.planner.models import Plan


class PlannerReasoner:

    def __init__(
        self,
        planner: DynamicPlanner | None = None,
    ):
        self.planner = planner or dynamic_planner

    def ready(
        self,
        plan: Plan,
    ) -> bool:

        return self.planner.analyze(plan).ready


planner_reasoner = PlannerReasoner()
