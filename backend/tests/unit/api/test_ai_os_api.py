import pytest

from app.api import ai_os as ai_os_module
from app.ai_os.models import AIOSResult
from app.schemas.ai_os import AIOSCommandRequest


@pytest.mark.asyncio
async def test_ai_os_api_runs_command(monkeypatch):
    calls = []
    monkeypatch.setattr(ai_os_module.owner_activity, "record_interaction",
                        lambda command: {"has_previous_interaction": False, "total_interactions": 1})

    async def fake_run_text(command, checkpoint=False, request_context=None, source="text"):
        calls.append(
            {
                "command": command,
                "checkpoint": checkpoint,
                "request_context": request_context,
                "source": source,
            }
        )
        return AIOSResult(
            command=command,
            response="done",
        )

    monkeypatch.setattr(ai_os_module.ai_os_service, "run_text", fake_run_text)

    response = await ai_os_module.run_command(
        AIOSCommandRequest(
            command="open notes",
            checkpoint=True,
            context={
                "url": "https://example.com",
            },
            source="browser-extension",
        )
    )

    assert response.response == "done"
    assert calls == [
        {
            "command": "open notes",
            "checkpoint": True,
            "request_context": {
                "url": "https://example.com",
                    "owner_activity": {"has_previous_interaction": False, "total_interactions": 1},
            },
            "source": "browser-extension",
        }
    ]
