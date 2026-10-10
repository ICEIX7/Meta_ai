import httpx
import pytest

from app.config.settings import settings
from app.decision.jev import JevDecisionService


@pytest.mark.asyncio
async def test_jev_uses_official_typed_question_schema(monkeypatch):
    captured = {}

    async def handler(request: httpx.Request):
        captured.update(__import__("json").loads(request.content))
        return httpx.Response(200, json={
            "model": "jev-latest",
            "answers": {
                "risk": {"type": "choice", "choice": "high", "confidence": 0.9, "probabilities": {"high": 0.9}},
                "next_action": {"type": "choice", "choice": "request_approval", "confidence": 0.8, "probabilities": {"request_approval": 0.8}},
                "needs_human_approval": {"type": "noul", "noul": 0.95},
            },
            "usage": {"input_tokens": 10, "output_tokens": 3},
        })

    monkeypatch.setattr(settings, "jev_enabled", True)
    monkeypatch.setattr(settings, "jev_api_key", "test-key")
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://api.typesafe.ai")
    try:
        result = await JevDecisionService(client).assess_project_change({"risk": "high"})
    finally:
        await client.aclose()

    assert captured["questions"]["needs_human_approval"]["type"] == "noul"
    assert captured["questions"]["risk"]["criteria"]["high"]
    assert result["decisions"] == {
        "risk": "high", "next_action": "request_approval", "needs_human_approval": True,
    }


@pytest.mark.asyncio
async def test_jev_falls_back_without_api_key(monkeypatch):
    monkeypatch.setattr(settings, "jev_api_key", "")
    result = await JevDecisionService().assess_project_change({"risk": "medium"})
    assert result["provider"] == "deterministic"
    assert result["decisions"]["next_action"] == "test"
