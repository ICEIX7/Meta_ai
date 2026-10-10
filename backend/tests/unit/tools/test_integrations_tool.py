import pytest

from app.config.settings import settings
from app.tools.integrations.tool import IntegrationsTool


@pytest.mark.asyncio
async def test_integrations_tool_reports_missing_calendar_credentials(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "google_calendar_credentials_path", str(tmp_path / "missing.json"))
    monkeypatch.setattr(settings, "google_calendar_token_path", str(tmp_path / "token.json"))
    monkeypatch.setattr(settings, "google_maps_api_key", "")
    monkeypatch.setattr(settings, "windy_point_forecast_api_key", "")
    monkeypatch.setattr(settings, "github_token", "")

    result = await IntegrationsTool().execute({"action": "status"})

    assert result["calendar"]["configured"] is False
    assert result["calendar"]["authorized"] is False
    assert result["maps"]["configured"] is False
    assert result["weather"]["configured"] is False
    assert result["github"]["configured"] is False
