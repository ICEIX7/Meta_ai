from app.llm.service import llm_service

from app.planner.models import Plan
from app.planner.parser import planner_parser
from app.planner.prompt import planner_prompt


class PlannerService:

    async def plan(
        self,
        user: str,
    ) -> Plan:

        system_prompt = planner_prompt.system()

        tool_prompt = planner_prompt.tools()

        response = await llm_service.chat(
            [
                {
                    "role": "system",
                    "content": f"""
        {system_prompt}

        Available Tools

        {tool_prompt}
        """,
                },
                {
                    "role": "user",
                    "content": user,
                },
            ]
        )

        return planner_parser.parse(response)


planner_service = PlannerService()
