import json
from datetime import UTC, datetime
from pathlib import Path

from app.tools.base import Tool


class RoutineTool(Tool):
    name = "routine"
    capability = "routine"
    description = "Create a daily routine plan and record progress check-ins"
    schema = {"type": "object", "required": ["action"], "properties": {
        "action": {"enum": ["plan", "list", "check_in"]}, "title": {"type": "string"},
        "start": {"type": "string"}, "end": {"type": "string"}, "routine_id": {"type": "string"},
        "status": {"type": "string"}, "note": {"type": "string"},
    }}

    def __init__(self, path: Path | None = None):
        self.path = path or Path("data/niva_routines.json")

    async def execute(self, arguments: dict):
        action = str(arguments.get("action") or "")
        data = self._read()
        if action == "plan":
            title = str(arguments.get("title") or "").strip()
            if not title:
                raise ValueError("Routine title is required")
            item = {
                "id": f"routine-{int(datetime.now(UTC).timestamp() * 1000)}",
                "title": title,
                "start": arguments.get("start"),
                "end": arguments.get("end"),
                "status": "planned",
                "created_at": datetime.now(UTC).isoformat(),
            }
            data.append(item)
            self._write(data)
            return item
        if action == "check_in":
            routine_id = str(arguments.get("routine_id") or "")
            item = next((entry for entry in data if entry["id"] == routine_id), None)
            if not item:
                raise KeyError(f"Routine not found: {routine_id}")
            item["status"] = str(arguments.get("status") or "completed")
            item["note"] = str(arguments.get("note") or "")
            item["checked_in_at"] = datetime.now(UTC).isoformat()
            self._write(data)
            return item
        if action == "list":
            return data
        raise ValueError(f"Unknown routine action: {action}")

    def _read(self):
        try:
            value = json.loads(self.path.read_text(encoding="utf-8"))
            return value if isinstance(value, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _write(self, data):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data[-1000:], ensure_ascii=False, indent=2), encoding="utf-8")


routine_tool = RoutineTool()
