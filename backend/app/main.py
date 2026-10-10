from fastapi import FastAPI
from contextlib import asynccontextmanager
import asyncio
from fastapi.middleware.cors import CORSMiddleware

from app.api.ai_os import router as ai_os_router
from app.api.approvals import router as approvals_router
from app.api.chat import router as chat_router
from app.api.dashboard import router as dashboard_router
from app.api.health import router as health_router
from app.api.runtime import router as runtime_router
from app.api.editor import router as editor_router
from app.core.config import settings
from app.editor.service import editor_context_service


@asynccontextmanager
async def lifespan(app):
    editor_context_service.token()
    async def expire_editor():
        while True:
            await asyncio.sleep(1)
            editor_context_service.metadata()
    cleanup = asyncio.create_task(expire_editor())
    try:
        yield
    finally:
        cleanup.cancel()
        await asyncio.gather(cleanup, return_exceptions=True)

app = FastAPI(
    title=settings.APP_NAME,
    lifespan=lifespan,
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
app.include_router(editor_router, prefix="/editor", tags=["Editor"])


@app.get("/")
async def root():
    return {"status": "running"}
