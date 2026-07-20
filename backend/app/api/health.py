from fastapi import APIRouter

from app.monitoring.service import monitoring_service


router = APIRouter()


@router.get("")
async def health():

    return monitoring_service.health()
