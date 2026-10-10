import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, AsyncIterator

from app.ai_os.service import ai_os_service
from app.streaming.progress import reset_progress_reporter, set_progress_reporter
from app.executor.safety import RunScope, run_scope, effect_ledger


@dataclass
class ExecutionSession:
    id: str
    command: str
    queue: asyncio.Queue[dict[str, Any]] = field(default_factory=asyncio.Queue)
    task: asyncio.Task | None = None
    cancelled: bool = False
    scope: RunScope | None = None


class ExecutionStreamService:
    def __init__(self):
        self._sessions: dict[str, ExecutionSession] = {}

    def create(self, command: str, request_id: str = "") -> ExecutionSession:
        if request_id:
            effect_ledger.claim(request_id, "transport.admission", {})
        session = ExecutionSession(id=str(uuid.uuid4()), command=command)
        self._sessions[session.id] = session
        return session

    async def run(self, session: ExecutionSession, **kwargs) -> None:
        async def emit(event: str, **payload: Any) -> None:
            await session.queue.put({
                "event": event,
                "run_id": session.id,
                "at": datetime.now(UTC).isoformat(),
                **payload,
            })

        async def progress(step_id: str, label: str, detail: str, status: str) -> None:
            await emit("progress", step_id=step_id, label=label, detail=detail, status=status)

        token = set_progress_reporter(progress)
        request = kwargs.get("request_context") or {}
        session.scope = RunScope(session.id, str(request.get("project_workspace") or ""))
        scope_token = run_scope.set(session.scope)
        try:
            await emit("started", label="Command received")
            await emit("planning", label="Routing intent and selecting tools")
            result = await ai_os_service.run_text(session.command, **kwargs)
            if session.cancelled:
                await emit("cancelled", label="Execution stopped")
                return
            verification_passed = result.verification is None or bool(result.verification.get("passed"))
            await emit("verified", label="Result checked", ok=result.ok and verification_passed,
                       verification=result.verification)
            await emit("completed", label="Response ready", result=result.model_dump(mode="json"))
        except asyncio.CancelledError:
            await emit("cancelled", label="Execution stopped")
        except Exception as exc:
            await emit("failed", label="Execution failed", error=str(exc))
        finally:
            run_scope.reset(scope_token)
            reset_progress_reporter(token)
            await session.queue.put({"event": "closed", "run_id": session.id})

    async def events(self, session: ExecutionSession) -> AsyncIterator[str]:
        try:
            while True:
                event = await session.queue.get()
                yield json.dumps(event, ensure_ascii=False) + "\n"
                if event["event"] == "closed":
                    break
        finally:
            self.cancel(session.id)
            if session.task and session.task is not asyncio.current_task():
                await asyncio.gather(session.task, return_exceptions=True)
            self._sessions.pop(session.id, None)

    def cancel(self, run_id: str) -> bool:
        session = self._sessions.get(run_id)
        if not session:
            return False
        session.cancelled = True
        if session.scope:
            session.scope.cancelled = True
        if session.task and not session.task.done():
            session.task.cancel()
            if session.scope is None:
                session.queue.put_nowait({"event": "closed", "run_id": session.id})
        return True


execution_stream_service = ExecutionStreamService()
