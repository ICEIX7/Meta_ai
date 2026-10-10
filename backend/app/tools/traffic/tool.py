from datetime import UTC, datetime
import re
from typing import Any
import httpx

from app.config.settings import settings
from app.tools.base import Tool


class TrafficTool(Tool):
    name = "traffic"
    capability = "realtime_traffic"
    description = "Read Longdo traffic incidents, floods, congestion, roadworks, rain, and open route context"
    schema = {
        "type": "object",
        "required": ["action"],
        "properties": {
            "action": {"enum": ["events", "current", "route", "map"]},
            "category": {"enum": ["all", "accident", "flood", "congestion", "roadwork", "rain", "closure"]},
            "query": {"type": "string"},
            "origin": {"type": "string"},
            "destination": {"type": "string"},
            "limit": {"type": "integer"},
        },
    }
    map_url = "https://traffic.longdo.com/main/"

    _category_terms = {
        "accident": ("อุบัติเหตุ", "รถชน", "รถคว่ำ", "accident", "collision"),
        "flood": ("น้ำท่วม", "น้ำรอการระบาย", "ท่วม", "flood"),
        "congestion": ("รถติด", "จราจรหนาแน่น", "ชะลอตัว", "traffic jam", "trafficjam", "congestion"),
        "roadwork": ("ก่อสร้าง", "ซ่อมถนน", "ปิดช่องทาง", "roadwork", "construction"),
        "rain": ("ฝนตก", "ฝน", "rain"),
        "closure": ("ปิดถนน", "ปิดการจราจร", "เบี่ยงจราจร", "road closed", "roadclosed", "diversion", "closure"),
    }

    def __init__(self, client_factory=None):
        self.client_factory = client_factory or httpx.AsyncClient

    async def execute(self, arguments: dict):
        action = str(arguments.get("action") or "").strip().lower()
        if action in {"route", "map"}:
            origin = str(arguments.get("origin") or "").strip()
            destination = str(arguments.get("destination") or "").strip()
            query = str(arguments.get("query") or "").strip()
            route_query = " ไป ".join(item for item in (origin, destination) if item) or query
            return {
                "available": True,
                "mode": "interactive_map",
                "map_url": self.map_url,
                "route_query": route_query,
                "api_key_configured": bool(settings.longdo_map_api_key),
                "source": "Longdo Traffic",
                "fetched_at": datetime.now(UTC).isoformat(),
            }
        if action not in {"events", "current"}:
            raise ValueError(f"Unknown traffic action: {action}")

        category = str(arguments.get("category") or "all").strip().lower()
        query = str(arguments.get("query") or "").strip().casefold()
        limit = min(30, max(1, int(arguments.get("limit") or 10)))
        try:
            async with self.client_factory(timeout=15) as client:
                response = await client.get(settings.longdo_event_feed_url)
                response.raise_for_status()
                payload = response.json()
            events = self._normalize_events(payload)
            filtered = [
                event for event in events
                if self._matches_category(event, category) and self._matches_query(event, query)
            ][:limit]
            return {
                "available": True,
                "events": filtered,
                "total_received": len(events),
                "category": category,
                "query": query,
                "map_url": self.map_url,
                "source": "Longdo Traffic event feed",
                "fetched_at": datetime.now(UTC).isoformat(),
            }
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            return {
                "available": False,
                "events": [],
                "category": category,
                "query": query,
                "map_url": self.map_url,
                "source": "Longdo Traffic",
                "fetched_at": datetime.now(UTC).isoformat(),
                "error": str(exc)[:300],
            }

    @classmethod
    def _normalize_events(cls, payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            raw_events = payload
        elif isinstance(payload, dict):
            raw_events = next(
                (payload[key] for key in ("events", "data", "result", "items") if isinstance(payload.get(key), list)),
                [],
            )
        else:
            raw_events = []
        normalized = []
        for raw in raw_events:
            if not isinstance(raw, dict):
                continue
            title = str(raw.get("title") or raw.get("description") or raw.get("title_th") or "").strip()
            if not title:
                continue
            event = {
                "id": str(raw.get("eid") or raw.get("id") or ""),
                "title": title[:500],
                "title_en": str(raw.get("title_en") or "")[:500],
                "description": str(raw.get("description") or "")[:1500],
                "category": cls._classify(f"{title} {raw.get('title_en', '')} {raw.get('icon', '')}"),
                "latitude": cls._number(raw.get("latitude") or raw.get("lat")),
                "longitude": cls._number(raw.get("longitude") or raw.get("lon") or raw.get("lng")),
                "start": raw.get("start") or raw.get("created") or raw.get("timestamp"),
                "stop": raw.get("stop") or raw.get("updated") or raw.get("lastupdate"),
                "icon": str(raw.get("icon") or ""),
                "contributor": str(raw.get("contributor") or raw.get("organization") or ""),
            }
            normalized.append(event)
        return normalized

    @classmethod
    def _classify(cls, text: str) -> str:
        lowered = text.casefold()
        for category, terms in cls._category_terms.items():
            if any(term in lowered for term in terms):
                return category
        return "other"

    @staticmethod
    def _number(value: Any) -> float | None:
        try:
            return float(value) if value not in {None, ""} else None
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _matches_category(event: dict[str, Any], category: str) -> bool:
        return category == "all" or event.get("category") == category

    @staticmethod
    def _matches_query(event: dict[str, Any], query: str) -> bool:
        if not query:
            return True
        terms = [term for term in re.findall(r"[\w\u0E00-\u0E7F]+", query) if len(term) > 1]
        if not terms:
            return True
        haystack = f"{event.get('title', '')} {event.get('title_en', '')} {event.get('description', '')}".casefold()
        return any(term in haystack for term in terms)


traffic_tool = TrafficTool()
