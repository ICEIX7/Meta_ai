import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, AsyncIterator

from app.ai_os.service import ai_os_service


@dataclass
class ExecutionSession:
    id: str
    command: str
    queue: asyncio.Queue[dict[str, Any]] = field(default_factory=asyncio.Queue)
    task: asyncio.Task | None = None
    cancelled: bool = False


class ExecutionStreamService:
    def __init__(self):
        self._sessions: dict[str, ExecutionSession] = {}

    def create(self, command: str) -> ExecutionSession:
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
            await session.queue.put({"event": "closed", "run_id": session.id})

    async def events(self, session: ExecutionSession) -> AsyncIterator[str]:
        while True:
            event = await session.queue.get()
            yield json.dumps(event, ensure_ascii=False) + "\n"
            if event["event"] == "closed":
                self._sessions.pop(session.id, None)
                break

    def cancel(self, run_id: str) -> bool:
        session = self._sessions.get(run_id)
        if not session:
            return False
        session.cancelled = True
        if session.task and not session.task.done():
            session.task.cancel()
        return True


execution_stream_service = ExecutionStreamService()
