from typing import Any

import httpx
from pydantic import BaseModel

from app.agent.service import agent_service
from app.ai_os.models import AIOSResult
from app.approvals import approval_service
from app.approvals.models import ApprovalCreateRequest
from app.checkpoints.store import checkpoint_store
from app.config.settings import settings
from app.context.manager import context_manager
from app.executor.models import ExecutorResult
from app.intent import intent_router
from app.intent.models import RoutedIntent
from app.llm.task_router import apply_task_profile
from app.memory.service import memory_service
from app.planner.models import Plan


class AIOSService:
    def __init__(
        self,
        agent=agent_service,
        context=context_manager,
        checkpoints=checkpoint_store,
        router=intent_router,
        memory=memory_service,
        approvals=approval_service,
    ):
        self.agent = agent
        self.context = context
        self.checkpoints = checkpoints
        self.router = router
        self.memory = memory
        self.approvals = approvals

    async def run_text(
        self,
        command: str,
        checkpoint: bool = False,
        request_context: dict[str, Any] | None = None,
        source: str = "text",
    ) -> AIOSResult:
        context = await self._context_snapshot(request_context)
        intent = self.router.route(command, context=context, source=source)
        selected_profile = apply_task_profile(intent.intent, command)
        context["runtime_route"] = {
            "profile": selected_profile,
            "intent": intent.intent,
        }
        checkpoint_id = None

        if checkpoint:
            saved = self.checkpoints.create(
                Plan(
                    goal=command,
                    reasoning="Text command checkpoint.",
                ),
                metadata={
                    "mode": "text",
                    "intent": intent.intent,
                    "profile": selected_profile,
                },
            )
            checkpoint_id = saved.id

        handled = await self._handle_routed_intent(
            command,
            intent,
            context,
            checkpoint_id,
        )
        if handled:
            return handled

        try:
            response = await self._run_agent_for_intent(command, intent, context)
        except Exception as exc:
            if checkpoint_id:
                self.checkpoints.fail(
                    checkpoint_id,
                    [],
                )

            message = self._friendly_error(exc)

            return AIOSResult(
                command=command,
                ok=False,
                response=message,
                error=message,
                checkpoint_id=checkpoint_id,
                context=context,
                intent=intent.model_dump(),
                actions=[action.model_dump() for action in intent.actions],
            )

        if checkpoint_id:
            self.checkpoints.complete(
                checkpoint_id,
                [],
            )

        return AIOSResult(
            command=command,
            response=response,
            checkpoint_id=checkpoint_id,
            context=context,
            intent=intent.model_dump(),
            actions=[action.model_dump() for action in intent.actions],
        )

    async def run_plan(
        self,
        plan: Plan,
        checkpoint: bool = True,
    ) -> AIOSResult:
        checkpoint_id = None

        if checkpoint:
            saved = self.checkpoints.create(
                plan,
                metadata={
                    "mode": "plan",
                },
            )
            checkpoint_id = saved.id

        results = await self.agent.execute(plan)

        if checkpoint_id:
            self.checkpoints.complete(
                checkpoint_id,
                results,
            )

        return AIOSResult(
            command=plan.goal,
            results=results,
            checkpoint_id=checkpoint_id,
            context=await self._context_snapshot(),
        )

    async def _context_snapshot(
        self,
        request_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            snapshot = await self.context.snapshot()
        except Exception as exc:
            return {
                "available": False,
                "error": f"Context snapshot unavailable: {exc}",
            }

        if isinstance(snapshot, BaseModel):
            data = snapshot.model_dump()

        elif isinstance(snapshot, dict):
            data = snapshot

        else:
            data = {
                "value": snapshot,
            }

        if request_context:
            data["request"] = request_context
            data.update(
                {
                    key: value
                    for key, value in request_context.items()
                    if key not in data
                }
            )

        return data

    async def _handle_routed_intent(
        self,
        command: str,
        intent: RoutedIntent,
        context: dict[str, Any],
        checkpoint_id: str | None,
    ) -> AIOSResult | None:
        if intent.intent == "open_url" and intent.actions:
            action = intent.actions[0]
            url = str(action.input.get("url"))
            if checkpoint_id:
                self.checkpoints.complete(checkpoint_id, [])
            self._remember_action(command, intent, {"url": url})
            return AIOSResult(
                command=command,
                response=f"เปิดสำเร็จแล้ว: {url}",
                checkpoint_id=checkpoint_id,
                context=context,
                intent=intent.model_dump(),
                actions=[item.model_dump() for item in intent.actions],
            )

        if intent.intent == "remember" and intent.actions:
            action = intent.actions[0]
            content = str(action.input.get("content") or intent.target or command)
            tags = list(action.input.get("tags") or intent.memory_tags or ["explicit"])
            self.memory.remember(
                content,
                tags=tags,
                metadata={
                    "source": "ai_os",
                    "command": command,
                    "intent": intent.intent,
                },
            )
            if checkpoint_id:
                self.checkpoints.complete(checkpoint_id, [])
            return AIOSResult(
                command=command,
                response=f"จำไว้แล้วครับ: {content}",
                checkpoint_id=checkpoint_id,
                context=context,
                intent=intent.model_dump(),
                actions=[item.model_dump() for item in intent.actions],
            )

        if intent.intent == "desktop_app" and intent.actions:
            action = intent.actions[0]
            approval = self.approvals.create(
                ApprovalCreateRequest(
                    title=f"Approve {action.type}",
                    description=f"NIVA wants to run {action.type} for {action.input.get('app', '')}.",
                    actions=[item.model_dump() for item in intent.actions],
                    source="ai_os",
                )
            )
            if checkpoint_id:
                self.checkpoints.complete(checkpoint_id, [])
            return AIOSResult(
                command=command,
                response=(
                    "เตรียมคำสั่ง desktop แล้วครับ กด approve ก่อนรัน: "
                    f"{action.type} {action.input.get('app', '')} "
                    f"(approval id: {approval.id})"
                ),
                checkpoint_id=checkpoint_id,
                context=context,
                intent=intent.model_dump(),
                actions=[item.model_dump() for item in intent.actions],
            )

        return None

    async def _run_agent_for_intent(
        self,
        command: str,
        intent: RoutedIntent,
        context: dict[str, Any],
    ):
        if intent.intent == "browser_analyze":
            page_context = context.get("request") if isinstance(context.get("request"), dict) else context
            return await self.agent.ask(
                self._browser_analysis_prompt(command, page_context)
            )

        if intent.intent == "question":
            return await self.agent.ask(command)

        if intent.intent == "vision_command":
            return await self.agent.ask(
                self._vision_analysis_prompt(command, context)
            )

        return await self.agent.run(command)

    def _browser_analysis_prompt(
        self,
        command: str,
        page_context: dict[str, Any],
    ) -> str:
        return "\n".join(
            [
                "Analyze the active browser page for the user. Answer in Thai unless the user asks otherwise.",
                f"User request: {command}",
                f"Title: {page_context.get('title', '')}",
                f"URL: {page_context.get('url', '')}",
                f"Selection: {page_context.get('selection', '')}",
                f"Visible page excerpt: {page_context.get('pageText', '')}",
            ]
        )

    def _vision_analysis_prompt(
        self,
        command: str,
        context: dict[str, Any],
    ) -> str:
        request_context = context.get("request") if isinstance(context.get("request"), dict) else context
        attachments = request_context.get("attachments") or request_context.get("files") or []
        image_metadata = request_context.get("imageMetadata") or request_context.get("vision") or {}

        return "\n".join(
            [
                "The user is asking about an attached image or file. Answer in Thai unless asked otherwise.",
                "If the selected model is text-only or the image pixels are not available to the model, say that clearly and explain what setup is needed.",
                "Do not invent license plate text, identity, nationality, medical, legal, or safety-critical facts from metadata alone.",
                "If vision model output is available in context, use it. Otherwise summarize available file metadata and ask for a vision-capable model.",
                f"User request: {command}",
                f"Attachments: {attachments}",
                f"Image metadata: {image_metadata}",
            ]
        )

    def _remember_action(
        self,
        command: str,
        intent: RoutedIntent,
        extra: dict[str, Any],
    ):
        self.memory.remember(
            f"{command} -> {intent.intent}",
            tags=["action", intent.intent],
            metadata={
                "source": "ai_os",
                "command": command,
                "intent": intent.intent,
                **extra,
            },
        )

    def _friendly_error(
        self,
        exc: Exception,
    ) -> str:
        if isinstance(exc, httpx.ConnectError):
            return (
                "โอเค อันนี้ตัว backend ยังอยู่ แต่คุยกับโมเดลไม่ติดครับ "
                "ถ้าใช้ Ollama ให้เปิด Ollama ก่อน แล้วเช็กว่าโมเดลที่เลือกมีอยู่จริง เดี๋ยว NIVA ถึงจะตอบลื่น"
            )

        if isinstance(exc, httpx.HTTPStatusError):
            status_code = exc.response.status_code

            if settings.llm_provider == "ollama" and status_code == 404:
                return (
                    f"ยังใช้โมเดลนี้ไม่ได้ครับ เพราะ Ollama ยังไม่มีโมเดล `{settings.ollama_model}` ในเครื่อง "
                    f"ให้ติดตั้งด้วยคำสั่ง `ollama pull {settings.ollama_model}` "
                    "หรือไปที่ Control Center แล้วเลือกโมเดล/โหมดที่ติดตั้งไว้แล้ว"
                )

            return f"LLM provider returned HTTP {status_code}. Check provider settings and API keys."

        if isinstance(exc, httpx.TimeoutException):
            return (
                f"โมเดลตอบช้าเกินเวลาครับ ตอนนี้ใช้ {settings.llm_profile} mode "
                f"({settings.llm_provider}:{settings.ollama_model if settings.llm_provider == 'ollama' else 'configured model'}). "
                "ถ้าอยากคุยลื่นๆ ให้สลับ Fast mode หรือใช้โมเดลเล็กกว่า เช่น qwen2.5:3b; "
                "ถ้าจะให้มันคิดหนักกว่านี้ค่อยเพิ่ม LLM_TIMEOUT_SECONDS ใน backend/.env"
            )

        return f"งานนี้ NIVA สะดุดครับ รายละเอียดจริงคือ: {exc}"


ai_os_service = AIOSService()
