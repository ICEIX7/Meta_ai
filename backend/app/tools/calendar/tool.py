import json
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

import httpx

from app.config.settings import settings
from app.tools.base import Tool


class CalendarTool(Tool):
    name = "calendar"
    capability = "calendar"
    description = "List, create, update, and delete Google Calendar events through OAuth"
    schema = {"type": "object", "required": ["action"], "properties": {
        "action": {"enum": ["list", "create", "update", "delete"]}, "calendar_id": {"type": "string"},
        "event_id": {"type": "string"}, "title": {"type": "string"}, "description": {"type": "string"},
        "start": {"type": "string"}, "end": {"type": "string"}, "timezone": {"type": "string"},
        "time_min": {"type": "string"}, "limit": {"type": "integer"}, "approved": {"type": "boolean"},
    }}

    async def execute(self, arguments: dict):
        action = str(arguments.get("action") or "")
        token = await self._access_token()
        calendar_id = quote(str(arguments.get("calendar_id") or "primary"), safe="")
        base = f"https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        async with httpx.AsyncClient(timeout=20, headers=headers) as client:
            if action == "list":
                params = {"singleEvents": "true", "orderBy": "startTime", "maxResults": min(100, int(arguments.get("limit") or 20))}
                if arguments.get("time_min"):
                    params["timeMin"] = str(arguments["time_min"])
                response = await client.get(base, params=params)
            elif action == "create":
                response = await client.post(base, json=self._event_body(arguments))
            elif action == "update":
                event_id = quote(str(arguments.get("event_id") or ""), safe="")
                if not event_id:
                    raise ValueError("event_id is required")
                response = await client.patch(f"{base}/{event_id}", json=self._event_body(arguments, partial=True))
            elif action == "delete":
                event_id = quote(str(arguments.get("event_id") or ""), safe="")
                if not event_id:
                    raise ValueError("event_id is required")
                response = await client.delete(f"{base}/{event_id}")
            else:
                raise ValueError(f"Unknown calendar action: {action}")
            if response.status_code == 401:
                raise PermissionError("Google Calendar OAuth token expired; authorize NIVA again")
            response.raise_for_status()
            return {"deleted": True} if action == "delete" else response.json()

    @staticmethod
    def _event_body(arguments: dict, partial: bool = False):
        body = {}
        if arguments.get("title") is not None:
            body["summary"] = str(arguments["title"])
        if arguments.get("description") is not None:
            body["description"] = str(arguments["description"])
        if arguments.get("start") is not None:
            body["start"] = {"dateTime": str(arguments["start"]), "timeZone": str(arguments.get("timezone") or "Asia/Bangkok")}
        if arguments.get("end") is not None:
            body["end"] = {"dateTime": str(arguments["end"]), "timeZone": str(arguments.get("timezone") or "Asia/Bangkok")}
        if not partial and ("summary" not in body or "start" not in body or "end" not in body):
            raise ValueError("title, start, and end are required")
        return body

    @staticmethod
    async def _access_token():
        path = Path(settings.google_calendar_token_path).expanduser()
        if not path.exists():
            raise RuntimeError("Google Calendar is not authorized; complete OAuth setup first")
        data = json.loads(path.read_text(encoding="utf-8"))
        token = str(data.get("access_token") or data.get("token") or "")
        expiry = str(data.get("expiry") or "")
        expired = False
        if expiry:
            try:
                parsed = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
                expired = parsed <= datetime.now(UTC)
            except ValueError:
                expired = False
        if expired and data.get("refresh_token"):
            credentials_path = Path(settings.google_calendar_credentials_path).expanduser()
            if not credentials_path.exists():
                raise RuntimeError("Calendar token expired and OAuth credentials JSON is missing")
            credentials = json.loads(credentials_path.read_text(encoding="utf-8"))
            client = credentials.get("installed") or credentials.get("web") or credentials
            async with httpx.AsyncClient(timeout=20) as http:
                response = await http.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": client.get("client_id"),
                        "client_secret": client.get("client_secret"),
                        "refresh_token": data["refresh_token"],
                        "grant_type": "refresh_token",
                    },
                )
                response.raise_for_status()
                refreshed = response.json()
            token = str(refreshed["access_token"])
            data["access_token"] = token
            data["token"] = token
            data["expiry"] = datetime.fromtimestamp(
                datetime.now(UTC).timestamp() + int(refreshed.get("expires_in", 3600)), UTC
            ).isoformat()
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if not token:
            raise RuntimeError("Google Calendar token file has no access token")
        return token


calendar_tool = CalendarTool()
