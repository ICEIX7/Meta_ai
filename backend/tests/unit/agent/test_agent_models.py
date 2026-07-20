from app.agent.models import AgentResult


def test_agent_result():

    result = AgentResult(
        results=[],
    )

    assert result.results == []
