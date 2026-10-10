import json
import re

from app.planner.models import Plan


class PlannerParser:

    def parse(
        self,
        text: str,
    ) -> Plan:
        value = text.strip()
        fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", value, re.IGNORECASE)
        if fenced:
            value = fenced.group(1).strip()
        if not value.startswith("{"):
            start = value.find("{")
            end = value.rfind("}")
            if start >= 0 and end > start:
                value = value[start:end + 1]
        data = json.loads(value)

        return Plan.model_validate(data)


planner_parser = PlannerParser()
