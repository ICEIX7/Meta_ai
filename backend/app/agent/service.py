from app.context.manager import context_manager
from app.prompt.builder import prompt_builder
from app.llm.service import llm_service
from app.planner.service import planner_service
from app.executor.service import executor_service
from app.planner.models import Plan
from app.planner.models import Task
from app.memory.service import memory_service
from app.memory.models import MemoryMessage
from app.agent.summary import agent_summary
from app.agent.reflection import agent_reflection
from app.agent.correction import agent_self_correction
from app.runtime.intelligence import intelligence_store


class AgentService:

    async def ask(
        self,
        user: str,
    ) -> str:
        return await self.ask_with_guidance(user)

    async def ask_with_guidance(
        self,
        user: str,
        guidance: str = "",
        history: list[MemoryMessage] | None = None,
        include_relevant_context: bool = True,
    ) -> str:

        # A request-scoped history keeps separate UI chats isolated. The global
        # in-process history is retained only for legacy callers that do not
        # provide their own conversation.
        prompt_history = memory_service.recent() if history is None else history
        relevant = memory_service.relevant(user) if include_relevant_context else []
        if relevant:
            memory_context = "\n".join(
                f"- [{item.memory_type}/{item.topic}] {item.content} (confidence={item.confidence:.2f}, source={item.metadata.get('source', 'unknown')}, verified={item.metadata.get('verified', False)}, recorded_at={item.metadata.get('recorded_at', item.created_at)})"
                for item in relevant
            )
            guidance = "\n".join(filter(None, [
                guidance,
                "Relevant typed memory selected by topic. Use only when it directly helps answer the latest message. "
                "Task/temporary/episodic memories from another subject must never steer this answer. "
                "Memory is evidence of a saved claim, not proof it is true. Do not describe unverified claims as verified facts. "
                "Newer user instructions override every memory:",
                memory_context,
            ]))
        entities = intelligence_store.relevant_entities(user) if include_relevant_context else []
        if entities:
            graph_context = "\n".join(
                f"- {item['name']} [{item['kind']}]: {item['properties']}"
                for item in entities
            )
            guidance = "\n".join(filter(None, [
                guidance,
                "Relevant knowledge graph entities. Treat properties as user-maintained context, not verified public facts:",
                graph_context,
            ]))
        memory_service.add_user(user)
        context = await context_manager.snapshot()
        messages = prompt_builder.build(
            context=context,
            history=prompt_history,
            tool_results="",
            user=user,
            guidance=guidance,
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

        retry_safe = {"browser.tabs", "browser.active_tab", "coding.inspect", "coding.search", "coding.diff",
                      "project.index", "project.context", "project.architecture", "project.status", "system.metrics"}
        if reflection.should_retry and all(action.type in retry_safe for task in plan.tasks for action in task.actions):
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
        try:
            plan = await planner_service.plan(user)
        except (ValueError, TypeError):
            # Local models occasionally emit almost-JSON plans. A malformed
            # planning envelope must not turn a normal request into a hard error.
            return await self.ask(user)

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
