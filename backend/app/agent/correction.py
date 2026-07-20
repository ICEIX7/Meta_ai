from copy import deepcopy

from app.agent.models import AgentReflection
from app.planner.models import Plan


class AgentSelfCorrection:

    def correct(
        self,
        plan: Plan,
        reflection: AgentReflection,
    ) -> Plan:

        corrected = Plan.model_validate(
            deepcopy(
                plan.model_dump()
            )
        )

        if not reflection.should_retry:
            return corrected

        for task in corrected.tasks:
            for action in task.actions:
                action.retry = max(
                    action.retry,
                    1,
                )

        return corrected


agent_self_correction = AgentSelfCorrection()
