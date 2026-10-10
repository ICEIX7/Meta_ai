import httpx
import pytest

from app.tools.traffic.tool import TrafficTool


def _client_factory(payload, status=200):
    def handler(request):
        return httpx.Response(status, json=payload, request=request)

    transport = httpx.MockTransport(handler)
    return lambda **kwargs: httpx.AsyncClient(transport=transport, **kwargs)


@pytest.mark.asyncio
async def test_traffic_tool_filters_longdo_flood_events_by_location():
    payload = {
        "events": [
            {"eid": "1", "title": "น้ำท่วมถนนบางนา-ตราด", "latitude": "13.66", "longitude": "100.64", "icon": "flood"},
            {"eid": "2", "title": "น้ำท่วมถนนแจ้งวัฒนะ", "latitude": "13.90", "longitude": "100.52", "icon": "flood"},
            {"eid": "3", "title": "อุบัติเหตุถนนบางนา-ตราด", "icon": "accident"},
        ]
    }
    tool = TrafficTool(client_factory=_client_factory(payload))

    result = await tool.execute({"action": "events", "category": "flood", "query": "บางนา"})

    assert result["available"] is True
    assert [event["id"] for event in result["events"]] == ["1"]
    assert result["events"][0]["category"] == "flood"
    assert result["source"] == "Longdo Traffic event feed"
    assert result["fetched_at"]


@pytest.mark.asyncio
async def test_traffic_tool_returns_map_fallback_when_feed_fails():
    tool = TrafficTool(client_factory=_client_factory({"error": "down"}, status=503))

    result = await tool.execute({"action": "events", "category": "accident"})

    assert result["available"] is False
    assert result["events"] == []
    assert result["map_url"] == "https://traffic.longdo.com/main/"


@pytest.mark.asyncio
async def test_traffic_route_returns_interactive_longdo_context():
    tool = TrafficTool()

    result = await tool.execute({"action": "route", "origin": "บางนา", "destination": "สีลม"})

    assert result["mode"] == "interactive_map"
    assert result["route_query"] == "บางนา ไป สีลม"
    assert result["map_url"] == "https://traffic.longdo.com/main/"
