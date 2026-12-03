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
from app.api.canva import router as canva_router
from app.api.native_chat import router as native_chat_router
from app.api.automation import router as automation_router
from app.core.config import settings
from app.editor.service import editor_context_service
from app.api.security import LocalAPISecurity, TRUSTED_ORIGINS, api_token


@asynccontextmanager
async def lifespan(app):
    api_token()
    editor_context_service.token()
    async def expire_editor():
        while True:
            await asyncio.sleep(1)
            editor_context_service.metadata()
            from app.voice.native_chat import native_chat
            await native_chat.expire()
    cleanup = asyncio.create_task(expire_editor())
    try:
        yield
    finally:
        from app.api.ai_os import task_manager
        await task_manager.close()
        cleanup.cancel()
        await asyncio.gather(cleanup, return_exceptions=True)
        from app.voice.asr import asr_service
        await asr_service.close()
        from app.voice.native_chat import native_chat
        await native_chat.stop()

app = FastAPI(
    title=settings.APP_NAME,
    lifespan=lifespan,
)

app.add_middleware(LocalAPISecurity)
app.add_middleware(
    CORSMiddleware,
    allow_origins=TRUSTED_ORIGINS,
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
app.include_router(canva_router, prefix="/integrations/canva", tags=["Canva"])
app.include_router(native_chat_router, prefix="/runtime/native-chat", tags=["Native Voice Experiment"])
app.include_router(automation_router, prefix="/automation", tags=["Automation Preparation"])


@app.get("/")
async def root():
    return {"status": "running"}
