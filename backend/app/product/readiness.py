from typing import Any

from app.approvals import approval_service
from app.config.settings import settings
from app.llm.task_router import model_capabilities
from app.llm.task_router import supports_vision
from app.memory.service import memory_service
from app.tools.registry import tool_registry


class ProductReadinessService:
    def snapshot(self) -> dict[str, Any]:
        checks = [
            self._check_backend(),
            self._check_local_model(),
            self._check_cloud_model(),
            self._check_vision(),
            self._check_tools(),
            self._check_memory(),
            self._check_permissions(),
            self._check_browser_agent(),
            self._check_desktop_bridge(),
            self._check_streaming(),
        ]
        completed = sum(1 for item in checks if item["status"] == "ready")
        partial = sum(1 for item in checks if item["status"] == "partial")
        score = round(((completed + partial * 0.5) / len(checks)) * 100)

        return {
            "scope": "configuration_checklist_not_product_acceptance",
            "acceptance_verified": False,
            "score": score,
            "stage": self._stage(score),
            "checks": checks,
            "recommendations": self._recommendations(checks),
            "runtime": {
                "provider": settings.llm_provider,
                "profile": settings.llm_profile,
                "model": self._active_model(),
                "capabilities": model_capabilities(settings.llm_provider, self._active_model()),
                "vision_ready": supports_vision(settings.llm_provider, self._active_model()),
            },
        }

    def _check_backend(self) -> dict[str, Any]:
        return self._check(
            "backend",
            "Backend API",
            "ready",
            "FastAPI backend is importable and serving dashboard/runtime routes.",
            "Keep backend running before opening dashboard, extension, or desktop shell.",
        )

    def _check_local_model(self) -> dict[str, Any]:
        return self._check(
            "local_model",
            "Local model route",
            "partial",
            f"Ollama route is configured for {settings.ollama_model}; this snapshot has not contacted the model.",
            "Run `ollama serve` and pull the selected model before using local chat.",
        )

    def _check_cloud_model(self) -> dict[str, Any]:
        configured = bool(settings.openai_api_key or settings.gemini_api_key or settings.typhoon_api_key or settings.compatible_api_key)
        return self._check(
            "cloud_model",
            "Cloud model fallback",
            "partial",
            "Cloud credentials exist but connectivity and quota are unverified." if configured else "No cloud provider key is configured yet.",
            "Add Gemini/OpenAI/Typhoon/OpenAI-compatible key for stronger reasoning and fallback.",
        )

    def _check_vision(self) -> dict[str, Any]:
        ready = supports_vision(settings.llm_provider, self._active_model()) or bool(settings.gemini_api_key or settings.openai_api_key)
        return self._check(
            "vision",
            "Vision analysis",
            "partial",
            "A vision-capable route is configured, but actual pixel analysis is unverified." if ready else "No confirmed vision-capable route; image metadata is not visual analysis.",
            "Use Gemini/OpenAI vision or an Ollama vision model such as llava/moondream/minicpm-v.",
        )

    def _check_tools(self) -> dict[str, Any]:
        tool_count = len(tool_registry.tools)
        return self._check(
            "tools",
            "Tool registry",
            "ready" if tool_count >= 6 else "partial",
            f"{tool_count} tools are registered.",
            "Keep tool metadata and validators updated before enabling deeper automation.",
        )

    def _check_memory(self) -> dict[str, Any]:
        long_term = len(memory_service.long_term())
        return self._check(
            "memory",
            "Persistent memory",
            "ready",
            f"SQLite-backed long-term memory is available with {long_term} records.",
            "Verify retrieval quality and owner deletion/retention behavior with real tasks.",
        )

    def _check_permissions(self) -> dict[str, Any]:
        pending = len(approval_service.list(include_resolved=False))
        return self._check(
            "permissions",
            "Approval gate",
            "ready",
            f"Approval service is active with {pending} pending approvals.",
            "Next: add per-site and per-action permission rules.",
        )

    def _check_browser_agent(self) -> dict[str, Any]:
        return self._check(
            "browser_agent",
            "Browser agent loop",
            "partial",
            "Extension can observe pages, infer actions, filter unsafe selectors, and ask approval.",
            "Verify real browser action/observation loops, stale-target handling and owner approvals.",
        )

    def _check_desktop_bridge(self) -> dict[str, Any]:
        return self._check(
            "desktop_bridge",
            "Desktop shell bridge",
            "partial",
            "Electron exposes backend, model, approval, file picker, and desktop state bridge methods.",
            "Verify existing tray, shortcut, context and IPC on macOS; release signing, notarization and installer remain separate checks.",
        )

    def _check_streaming(self) -> dict[str, Any]:
        return self._check(
            "streaming",
            "Streaming responses",
            "partial",
            "Execution progress is connected through /os/run/stream; some text routes still stream a completed response.",
            "Verify cancellation and disconnect recovery against real providers; do not equate chunking final text with native token streaming.",
        )

    def _check(
        self,
        key: str,
        label: str,
        status: str,
        detail: str,
        next_step: str,
    ) -> dict[str, str]:
        return {
            "key": key,
            "label": label,
            "status": status,
            "detail": detail,
            "next_step": next_step,
        }

    def _active_model(self) -> str:
        if settings.llm_provider == "ollama":
            return settings.ollama_model
        if settings.llm_provider == "openai":
            return settings.openai_model
        if settings.llm_provider == "gemini":
            return settings.gemini_model
        if settings.llm_provider == "typhoon":
            return settings.typhoon_model
        if settings.llm_provider == "compatible":
            return settings.compatible_model
        return "unknown"

    def _stage(
        self,
        score: int,
    ) -> str:
        return "Configuration checklist (not acceptance certification)"

    def _recommendations(
        self,
        checks: list[dict[str, Any]],
    ) -> list[str]:
        return [
            item["next_step"]
            for item in checks
            if item["status"] != "ready"
        ][:5]


product_readiness_service = ProductReadinessService()
