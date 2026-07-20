import pytest

from app.api.dashboard import dashboard_memory
from app.api.dashboard import dashboard_planner_preview
from app.api.dashboard import dashboard_readiness
from app.api.dashboard import dashboard_settings
from app.api.dashboard import dashboard_status
from app.api.dashboard import dashboard_tools
from app.memory.service import memory_service
from app.schemas.dashboard import PlannerPreviewRequest


@pytest.mark.asyncio
async def test_dashboard_tools_returns_registered_tools():
    response = await dashboard_tools()

    names = {tool["name"] for tool in response["tools"]}

    assert "browser" in names
    assert "desktop" in names
    assert "llm" in names
    assert "desktop" in response["capabilities"]


@pytest.mark.asyncio
async def test_dashboard_memory_returns_history_and_long_term():
    memory_service.clear()
    memory_service.clear_long_term()

    memory_service.add_user("hello")
    memory_service.remember("project detail", tags=["project"])

    response = await dashboard_memory()

    assert response["history"][0].content == "hello"
    assert response["long_term"][0].tags == ["project"]

    memory_service.clear()
    memory_service.clear_long_term()


@pytest.mark.asyncio
async def test_dashboard_readiness_returns_product_snapshot():
    response = await dashboard_readiness()

    assert response["stage"]
    assert response["checks"]
    assert "runtime" in response


@pytest.mark.asyncio
async def test_dashboard_status_and_settings():
    status = await dashboard_status()
    settings_response = await dashboard_settings()

    assert status["backend"] == "ok"
    assert "llm_provider" in settings_response
    assert "configured" in settings_response["openai"]


@pytest.mark.asyncio
async def test_dashboard_planner_preview_returns_plan():
    response = await dashboard_planner_preview(
        PlannerPreviewRequest(
            command="open browser",
        )
    )

    assert response.goal == "open browser"
    assert len(response.tasks) == 3
    assert response.tasks[1].depends_on == [1]
