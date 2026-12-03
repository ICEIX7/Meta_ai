from fastapi import APIRouter

from app.monitoring.service import monitoring_service


router = APIRouter()
BACKEND_PROTOCOL_VERSION = "2026-11-02-reliability-runtime-v85"


@router.get("")
async def health():

    return monitoring_service.health()


@router.get("/build")
async def build_health():
    """Advertise policy and profile identity before a desktop reuses this server."""
    from app.config.settings import settings
    return {"status": "ok", "protocol": BACKEND_PROTOCOL_VERSION,
            "local_models_only": settings.local_models_only,
            "desktop_cloud_text_only":settings.desktop_cloud_text_only,
            "cloud_text_provider":settings.desktop_cloud_provider,
            "voice_local_only":settings.voice_local_only,
            "local_text_models": {"fast": settings.ollama_fast_model,
                                  "smart": settings.ollama_smart_model}}


@router.get("/components")
async def component_health():
    """Read-only component health; callers recover only the failed component."""
    from app.checkpoints.store import checkpoint_store
    from app.editor.service import editor_context_service
    from app.memory.repository import memory_repository
    from app.runtime.service import runtime_service
    model = await runtime_service.model_health()
    editor = editor_context_service.workspace_metadata()
    checkpoints = checkpoint_store.list()
    return {
        "status": "ok" if model.ok else "degraded",
        "components": {
            "backend": {"ok": True},
            "model": model.model_dump(),
            "editor_bridge": {"ok": bool(editor.get("available")), **editor},
            "memory": {"ok": True, "items": len(memory_repository.long_term())},
            "checkpoint_journal": {
                "ok": True,
                "items": len(checkpoints),
                "needs_attention": sum(item.status == "needs_attention" for item in checkpoints),
            },
        },
    }
