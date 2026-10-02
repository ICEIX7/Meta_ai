from app.agent.service import agent_service
from app.multi_agent.models import AgentRole
from app.multi_agent.models import AgentTask
from app.multi_agent.models import MultiAgentResult
from app.multi_agent.models import RoutedAgentResult
from app.multi_agent.models import RunnableAgent


class MultiAgentOrchestrator:
    def __init__(
        self,
    ):
        self._agents: dict[str, tuple[AgentRole, RunnableAgent]] = {}

    def register(
        self,
        role: AgentRole,
        agent: RunnableAgent,
    ):
        self._agents[role.name] = (
            role,
            agent,
        )

    def unregister(
        self,
        name: str,
    ):
        self._agents.pop(name, None)

    def clear(
        self,
    ):
        self._agents.clear()

    def roles(
        self,
    ) -> list[AgentRole]:
        return [role for role, _ in self._agents.values()]

    def select(
        self,
        task: AgentTask,
    ) -> str:
        if task.assigned_agent:
            if task.assigned_agent not in self._agents:
                raise ValueError(f"Agent not registered: {task.assigned_agent}")
            return task.assigned_agent

        if task.capability:
            for name, (role, _) in self._agents.items():
                if task.capability in role.capabilities:
                    return name

        if not self._agents:
            raise ValueError("No agents registered")

        return next(iter(self._agents))

    async def run(
        self,
        goal: str,
        tasks: list[AgentTask],
        verify: bool = False,
    ) -> MultiAgentResult:
        results: list[RoutedAgentResult] = []

        for task in tasks:
            agent_name = self.select(task)
            _, agent = self._agents[agent_name]

            try:
                output = await agent.run(task.prompt)
                results.append(
                    RoutedAgentResult(
                        agent=agent_name,
                        task=task.title,
                        output=output,
                    )
                )
            except Exception as exc:
                results.append(
                    RoutedAgentResult(
                        agent=agent_name,
                        task=task.title,
                        error=str(exc),
                    )
                )

        verification = None
        if verify and results:
            verifier_task = AgentTask(
                title="verify results",
                prompt=(
                    f"Verify whether these results satisfy the goal '{goal}'. "
                    f"Identify unsupported claims or missing work: {results}"
                ),
                capability="verification",
            )
            try:
                verifier_name = self.select(verifier_task)
                _, verifier = self._agents[verifier_name]
                output = await verifier.run(verifier_task.prompt)
                verification = RoutedAgentResult(agent=verifier_name, task=verifier_task.title, output=output)
            except Exception as exc:
                verification = RoutedAgentResult(agent="verifier", task=verifier_task.title, error=str(exc))

        return MultiAgentResult(
            goal=goal,
            results=results,
            verification=verification,
        )


multi_agent_orchestrator = MultiAgentOrchestrator()
multi_agent_orchestrator.register(
    AgentRole(
        name="default",
        description="General AI-OS agent",
        capabilities=[
            "agent",
            "planning",
            "desktop",
            "browser",
            "filesystem",
            "terminal",
            "vscode",
            "llm",
            "verification",
        ],
    ),
    agent_service,
)
