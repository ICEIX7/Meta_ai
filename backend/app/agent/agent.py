from app.agent.service import agent_service


class Agent:

    async def run(
        self,
        message: str,
    ):
        return await agent_service.run(message)


agent = Agent()
