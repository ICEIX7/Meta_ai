import pytest

from app.api.health import health
from app.monitoring.service import monitoring_service


@pytest.mark.asyncio
async def test_health_api_returns_monitoring_health():
    monitoring_service.clear()

    response = await health()

    assert response.status == "ok"
    assert response.metrics.counters == {}
