import json

from app.planner.models import Plan


class PlannerParser:

    def parse(
        self,
        text: str,
    ) -> Plan:

        data = json.loads(text)

        return Plan.model_validate(data)


planner_parser = PlannerParser()
