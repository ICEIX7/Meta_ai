from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.ai_os import router as ai_os_router
from app.api.approvals import router as approvals_router
from app.api.chat import router as chat_router
from app.api.dashboard import router as dashboard_router
from app.api.health import router as health_router
from app.api.runtime import router as runtime_router
from app.core.config import settings

app = FastAPI(
    title=settings.APP_NAME,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "*",
    ],
    allow_credentials=False,
    allow_methods=[
        "*",
    ],
    allow_headers=[
        "*",
    ],
)

app.include_router(
    auth_router,
    prefix="/auth",
    tags=["Auth"],
)

app.include_router(
    chat_router,
    prefix="/chat",
    tags=["Chat"],
)

app.include_router(
    health_router,
    prefix="/health",
    tags=["Health"],
)

app.include_router(
    ai_os_router,
    prefix="/os",
    tags=["AI-OS"],
)

app.include_router(
    dashboard_router,
    prefix="/dashboard",
    tags=["Dashboard"],
)

app.include_router(
    runtime_router,
    prefix="/runtime",
    tags=["Runtime"],
)

app.include_router(
    approvals_router,
    prefix="/approvals",
    tags=["Approvals"],
)


@app.get("/")
async def root():
    return {"status": "running"}
