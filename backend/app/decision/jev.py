from typing import Any

import httpx

from app.config.settings import settings


class JevDecisionService:
    def __init__(self, client: httpx.AsyncClient | None = None):
        self.client = client

    def status(self) -> dict[str, Any]:
        return {
            "enabled": settings.jev_enabled and not settings.local_models_only,
            "configured": bool(settings.jev_api_key) and not settings.local_models_only,
            "model": settings.jev_model,
            "role": "typed project decisions and risk assessment; not chat or code generation",
        }

    async def evaluate(self, state: Any, questions: dict[str, Any]) -> dict[str, Any]:
        if settings.local_models_only or not settings.jev_enabled or not settings.jev_api_key:
            return {"provider": "deterministic", "model": None, "decisions": self._fallback(state, questions)}
        payload = {"state": state, "model": settings.jev_model, "questions": questions}
        headers = {"Authorization": f"Bearer {settings.jev_api_key}"}
        try:
            if self.client:
                response = await self.client.post("/v1/systemone", json=payload, headers=headers)
            else:
                async with httpx.AsyncClient(
                    base_url=settings.jev_base_url.rstrip("/"), timeout=settings.jev_timeout_seconds,
                ) as client:
                    response = await client.post("/v1/systemone", json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            return {
                "provider": "jev",
                "model": data.get("model", settings.jev_model),
                "decisions": self._normalize_answers(data.get("answers", {})),
                "usage": data.get("usage", {}),
            }
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            return {
                "provider": "deterministic", "model": None,
                "decisions": self._fallback(state, questions), "fallback_reason": type(exc).__name__,
            }

    async def assess_project_change(self, impact: dict[str, Any]) -> dict[str, Any]:
        questions = {
            "risk": {
                "type": "choice", "instructions": "Classify the change risk.",
                "criteria": {"low": "Narrow and isolated", "medium": "Multiple dependents or tests", "high": "Configuration, broad impact, or irreversible risk"},
            },
            "next_action": {
                "type": "choice", "instructions": "Choose the safest useful next action.",
                "criteria": {"inspect": "Gather more context", "test": "Run relevant tests", "request_approval": "Ask the owner before changing anything", "proceed": "Safe to continue with a dry run"},
            },
            "needs_human_approval": {
                "type": "noul", "instructions": "Does this change require explicit human approval?",
                "criteria": {"true": "High-impact, sensitive, destructive, or uncertain", "false": "Read-only or safely reversible"},
            },
        }
        result = await self.evaluate({"task": "project_change", "impact": impact}, questions)
        result["deterministic_impact"] = impact
        return result

    @staticmethod
    def _fallback(state: Any, questions: dict[str, Any]) -> dict[str, Any]:
        impact = state.get("impact", {}) if isinstance(state, dict) else {}
        risk = impact.get("risk", "medium")
        defaults = {
            "risk": risk,
            "next_action": "request_approval" if risk == "high" else "test" if risk == "medium" else "inspect",
            "needs_human_approval": risk == "high",
        }
        return {name: defaults.get(name, spec.get("default") if isinstance(spec, dict) else None) for name, spec in questions.items()}

    @staticmethod
    def _normalize_answers(answers: dict[str, Any]) -> dict[str, Any]:
        normalized: dict[str, Any] = {}
        for name, answer in answers.items():
            if not isinstance(answer, dict):
                normalized[name] = answer
            elif answer.get("type") == "choice":
                normalized[name] = answer.get("choice")
            elif answer.get("type") == "noul":
                normalized[name] = float(answer.get("noul", 0.0)) >= 0.5
            elif answer.get("type") == "score":
                normalized[name] = answer.get("score")
            else:
                normalized[name] = answer
        return normalized


jev_decision_service = JevDecisionService()
