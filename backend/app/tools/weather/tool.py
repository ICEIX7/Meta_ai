import httpx
from datetime import UTC, datetime

from app.tools.base import Tool


class WeatherTool(Tool):
    name = "weather"
    capability = "weather"
    description = "Read current conditions, hourly forecast, and derived weather hazards"
    schema = {"type": "object", "required": ["action"], "properties": {
        "action": {"enum": ["current", "forecast", "alerts"]}, "latitude": {"type": "number"},
        "longitude": {"type": "number"}, "timezone": {"type": "string"}, "days": {"type": "integer"},
    }}

    async def execute(self, arguments: dict):
        action = str(arguments.get("action") or "")
        latitude = float(arguments.get("latitude", 13.7563))
        longitude = float(arguments.get("longitude", 100.5018))
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "timezone": str(arguments.get("timezone") or "Asia/Bangkok"),
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,weather_code,wind_speed_10m,wind_gusts_10m",
            "hourly": "temperature_2m,precipitation_probability,precipitation,rain,weather_code,wind_speed_10m,wind_gusts_10m",
            "forecast_days": min(7, max(1, int(arguments.get("days") or 2))),
        }
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get("https://api.open-meteo.com/v1/forecast", params=params)
            response.raise_for_status()
            data = response.json()
        metadata = {"source": "Open-Meteo", "fetched_at": datetime.now(UTC).isoformat(), "timezone": params["timezone"], "location": {"latitude": latitude, "longitude": longitude}}
        if action == "current":
            return {**metadata, "current": data.get("current", {})}
        if action == "forecast":
            return {**metadata, "hourly": data.get("hourly", {})}
        if action == "alerts":
            return {**metadata, "hourly": data.get("hourly", {}), "alerts": self._alerts(data.get("hourly", {}))}
        raise ValueError(f"Unknown weather action: {action}")

    @staticmethod
    def _alerts(hourly: dict):
        alerts = []
        times = hourly.get("time", [])
        rain = hourly.get("precipitation_probability", [])
        gusts = hourly.get("wind_gusts_10m", [])
        codes = hourly.get("weather_code", [])
        for index, timestamp in enumerate(times[:24]):
            probability = int(rain[index] or 0) if index < len(rain) else 0
            gust = float(gusts[index] or 0) if index < len(gusts) else 0
            code = int(codes[index] or 0) if index < len(codes) else 0
            if probability >= 60:
                alerts.append({"kind": "rain", "time": timestamp, "probability": probability, "severity": "high" if probability >= 80 else "moderate"})
            if gust >= 50:
                alerts.append({"kind": "strong_wind", "time": timestamp, "gust_kmh": gust, "severity": "high"})
            if code in {95, 96, 99}:
                alerts.append({"kind": "thunderstorm", "time": timestamp, "weather_code": code, "severity": "high"})
        return alerts


weather_tool = WeatherTool()
