from pathlib import Path

from app.config.settings import settings
from app.tools.base import Tool


class IntegrationsTool(Tool):
    name = "integrations"
    capability = "integration_status"
    description = "Report whether Calendar, Maps, weather, GitHub, vision and voice integrations are configured"
    schema = {"required": ["action"]}

    async def execute(self, arguments: dict):
        from app.integrations.canva import canva_service
        action = str(arguments.get("action") or "").strip().lower()
        if action != "status":
            raise ValueError(f"Unknown integrations action: {action}")
        calendar_credentials = Path(settings.google_calendar_credentials_path).expanduser() if settings.google_calendar_credentials_path else None
        calendar_token = Path(settings.google_calendar_token_path).expanduser()
        return {
            "canva": canva_service.status(),
            "calendar": {
                "configured": bool(calendar_credentials and calendar_credentials.exists()),
                "authorized": calendar_token.exists(),
                "requires": "Google OAuth desktop credentials JSON and one-time user authorization",
            },
            "maps": {"configured": bool(settings.google_maps_api_key)},
            "longdo_traffic": {
                "event_feed": bool(settings.longdo_event_feed_url),
                "route_api_key": bool(settings.longdo_map_api_key),
            },
            "weather": {"configured": bool(settings.windy_point_forecast_api_key)},
            "github": {"configured": bool(settings.github_token)},
            "vision": {
                "cloud": bool(settings.gemini_api_key or settings.openai_api_key),
                "local_model": settings.ollama_vision_model,
            },
            "voice": {
                "local_whisper": bool(settings.whisper_fallback_enabled),
                "openai_model": settings.openai_transcription_model if settings.openai_api_key else None,
                "gemini_model": settings.gemini_transcription_model if settings.gemini_api_key else None,
            },
        }


integrations_tool = IntegrationsTool()
