import hashlib
import json
from datetime import UTC, datetime
from typing import Any

from app.config.settings import settings
from app.llm.task_router import provider_configured, provider_model
from app.privacy import privacy_service
from app.runtime.intelligence import intelligence_store


class AdvancedRuntimeService:
    def attention_policy(self, context: dict[str, Any]) -> dict[str, Any]:
        focused = str(context.get("appName") or context.get("focused_app") or "")
        title = str(context.get("windowTitle") or "")
        dnd = bool(context.get("do_not_disturb"))
        busy = any(term in f"{focused} {title}".lower() for term in ("zoom", "meet", "teams", "presentation", "full screen"))
        if dnd or busy:
            return {"mode": "inbox", "may_speak": False, "may_notify": False, "reason": "User attention is protected."}
        return {"mode": "ambient", "may_speak": True, "may_notify": True, "reason": "No focus suppression signal detected."}

    def proactive(self, context: dict[str, Any]) -> dict[str, Any]:
        policy = self.attention_policy(context)
        suggestions = []
        if policy["mode"] == "ambient":
            if context.get("battery_percent") is not None and int(context["battery_percent"]) <= 20:
                suggestions.append({"kind": "battery", "message": "แบตเตอรี่ใกล้หมด ควรเสียบชาร์จ", "confidence": 1.0})
            if context.get("repeated_error"):
                suggestions.append({"kind": "self_heal", "message": "พบข้อผิดพลาดซ้ำ ให้ NIVA ตรวจระบบไหม", "confidence": 0.9})
            if context.get("pending_workflow"):
                suggestions.append({"kind": "workflow", "message": "มี workflow ที่ทำค้างไว้ ต้องการทำต่อไหม", "confidence": 0.75})
        return {"policy": policy, "suggestions": suggestions}

    def diagnostics(self) -> dict[str, Any]:
        # Import lazily so runtime diagnostics does not create a tools/runtime
        # import cycle while the application is still starting.
        from app.tools.registry import tool_registry

        providers = {}
        for name in ("typhoon", "gemini", "openai", "ollama", "compatible"):
            providers[name] = {"configured": provider_configured(name), "model": provider_model(name)}
        configured = [name for name, item in providers.items() if item["configured"]]
        recommendations = self._recommendations(providers)
        ok = bool(tool_registry.tools) and bool(configured)
        return {
            "ok": ok,
            "summary": "NIVA พร้อมใช้งาน" if ok else "NIVA ยังตั้งค่าไม่ครบ",
            "configured_providers": configured,
            "providers": providers,
            "tools": sorted(tool_registry.tools),
            "tool_count": len(tool_registry.tools),
            "fallback": {"enabled": settings.offline_fallback_enabled, "provider": settings.offline_fallback_provider},
            "recommendations": recommendations,
        }

    def sandbox_preview(self, goal: str, actions: list[dict[str, Any]]) -> dict[str, Any]:
        preview = []
        risk = "low"
        for action in actions:
            action_type = str(action.get("type") or "unknown")
            destructive = any(term in action_type for term in ("delete", "remove", "send", "purchase", "write", "run"))
            if destructive:
                risk = "high"
            preview.append({"type": action_type, "input": privacy_service.redact(action.get("input", {})),
                            "would_execute": True, "requires_approval": destructive})
        return {"goal": goal, "dry_run": True, "risk": risk, "actions": preview,
                "diff_summary": f"{len(preview)} action(s) would run; no side effects were applied."}

    def handoff(self, state: dict[str, Any]) -> dict[str, Any]:
        safe_state = privacy_service.redact(state)
        serialized = json.dumps(safe_state, ensure_ascii=False, sort_keys=True)
        return {"handoff_id": hashlib.sha256(serialized.encode()).hexdigest()[:16], "state": safe_state,
                "created_at": datetime.now(UTC).isoformat(), "local_only": True}

    def _recommendations(self, providers):
        result = []
        if not providers["typhoon"]["configured"]:
            result.append("Add TYPHOON_API_KEY to enable the primary model.")
        if settings.offline_fallback_enabled and not providers["ollama"]["configured"]:
            result.append("Start Ollama or disable offline fallback.")
        return result


advanced_runtime_service = AdvancedRuntimeService()
