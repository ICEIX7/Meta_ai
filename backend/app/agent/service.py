from app.context.manager import context_manager
from app.prompt.builder import prompt_builder
from app.llm.service import llm_service
from app.planner.service import planner_service
from app.executor.service import executor_service
from app.planner.models import Plan
from app.planner.models import Task
from app.memory.service import memory_service
from app.agent.summary import agent_summary
from app.agent.reflection import agent_reflection
from app.agent.correction import agent_self_correction


class AgentService:

    async def ask(
        self,
        user: str,
    ) -> str:

        memory_service.add_user(user)
        history = memory_service.recent()
        context = await context_manager.snapshot()
        messages = prompt_builder.build(
            context=context,
            history=history,
            tool_results="",
            user=user,
        )

        response = await llm_service.chat(messages)

        memory_service.add_assistant(response)

        return response

    async def execute(
        self,
        plan: Plan,
    ):

        results = await executor_service.execute(plan)

        reflection = agent_reflection.reflect(results)

        if reflection.should_retry:
            corrected_plan = agent_self_correction.correct(
                plan,
                reflection,
            )

            results = await executor_service.execute(corrected_plan)

            reflection = agent_reflection.reflect(results)

        return results

    async def run(
        self,
        user: str,
    ):

        plan = await planner_service.plan(user)

        if len(plan.tasks) == 0:
            return await self.ask(user)

        if self._looks_like_plain_response_plan(plan.tasks):
            return await self.ask(user)

        return await self.execute(plan)

    def _looks_like_plain_response_plan(
        self,
        tasks: list[Task],
    ) -> bool:
        if len(tasks) != 1:
            return False

        task = tasks[0]

        if task.capability.lower() in {"response", "chat", "conversation"}:
            return True

        if len(task.actions) != 1:
            return False

        action_type = task.actions[0].type.lower()

        return action_type in {"response", "chat", "conversation", "answer"}


agent_service = AgentService()
