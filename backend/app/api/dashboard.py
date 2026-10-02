import app.tools  # noqa: F401

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config.settings import settings
from app.memory.service import memory_service
from app.monitoring.service import monitoring_service
from app.planner.models import Action
from app.planner.models import Plan
from app.planner.models import Task
from app.product import product_readiness_service
from app.schemas.dashboard import PlannerPreviewRequest
from app.tools.registry import tool_registry

router = APIRouter()


class MemoryUpdateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=10_000)
    tags: list[str] | None = None


@router.get(
    "/status",
)
async def dashboard_status():
    return {
        "phase": "Frontend Dashboard",
        "backend": "ok",
        "health": monitoring_service.health(),
        "tools": len(tool_registry.tools),
        "memory": {
            "short_term": len(memory_service.history()),
            "long_term": len(memory_service.long_term()),
        },
    }


@router.get(
    "/tools",
)
async def dashboard_tools():
    tools = []

    for name, tool in tool_registry.tools.items():
        metadata = tool_registry.metadata(name)
        tools.append(
            {
                "name": name,
                "capability": getattr(tool, "capability", name),
                "description": metadata.description if metadata else "",
                "input_schema": metadata.input_schema if metadata else None,
                "output_schema": metadata.output_schema if metadata else None,
                "examples": metadata.examples if metadata else None,
            }
        )

    return {
        "tools": tools,
        "capabilities": tool_registry.capabilities(),
    }


@router.get(
    "/memory",
)
async def dashboard_memory():
    return {
        "history": memory_service.history(),
        "recent": memory_service.recent(),
        "long_term": memory_service.long_term(),
    }


@router.patch("/memory/{memory_id}")
async def dashboard_update_memory(memory_id: int, data: MemoryUpdateRequest):
    memory = memory_service.update_long_term(memory_id, data.content, data.tags)
    if memory is None:
        raise HTTPException(status_code=404, detail="Memory not found")
    return memory


@router.delete("/memory/{memory_id}")
async def dashboard_delete_memory(memory_id: int):
    if not memory_service.delete_long_term(memory_id):
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"ok": True, "id": memory_id}


@router.get(
    "/settings",
)
async def dashboard_settings():
    return {
        "llm_provider": settings.llm_provider,
        "llm_profile": settings.llm_profile,
        "ollama": {
            "base_url": settings.ollama_base_url,
            "model": settings.ollama_model,
            "fast_model": settings.ollama_fast_model,
            "smart_model": settings.ollama_smart_model,
        },
        "openai": {
            "model": settings.openai_model,
            "configured": bool(settings.openai_api_key),
        },
        "gemini": {
            "model": settings.gemini_model,
            "configured": bool(settings.gemini_api_key),
        },
        "typhoon": {
            "base_url": settings.typhoon_base_url,
            "model": settings.typhoon_model,
            "configured": bool(settings.typhoon_api_key),
        },
        "compatible": {
            "provider_name": settings.compatible_provider_name,
            "base_url": settings.compatible_base_url,
            "model": settings.compatible_model,
            "configured": bool(settings.compatible_api_key),
        },
    }


@router.get(
    "/readiness",
)
async def dashboard_readiness():
    return product_readiness_service.snapshot()


@router.post(
    "/planner/preview",
    response_model=Plan,
)
async def dashboard_planner_preview(
    data: PlannerPreviewRequest,
):
    command = data.command.strip() or "Handle user command"

    return Plan(
        goal=command,
        reasoning="Dashboard preview plan. Runtime planning still happens through AgentService.",
        tasks=[
            Task(
                id=1,
                title="Understand command",
                description="Build context and decide the required capabilities.",
                capability="agent",
                actions=[
                    Action(
                        type="llm.chat",
                        input={
                            "prompt": command,
                        },
                    )
                ],
            ),
            Task(
                id=2,
                title="Execute selected tools",
                description="Run the generated tool actions through the executor.",
                capability="executor",
                depends_on=[
                    1,
                ],
            ),
            Task(
                id=3,
                title="Return response",
                description="Summarize results and answer the user.",
                capability="agent",
                depends_on=[
                    2,
                ],
            ),
        ],
    )
