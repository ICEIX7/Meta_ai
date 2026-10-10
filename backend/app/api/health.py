from fastapi import APIRouter

from app.monitoring.service import monitoring_service


router = APIRouter()
BACKEND_PROTOCOL_VERSION = "2026-10-07-longdo-traffic-v10"


@router.get("")
async def health():

    return monitoring_service.health()


@router.get("/build")
async def build_health():
    return {"status": "ok", "protocol": BACKEND_PROTOCOL_VERSION}
