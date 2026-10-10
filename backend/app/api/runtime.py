from fastapi import APIRouter, Request
import base64
import binascii
from app.config.settings import settings
from fastapi import HTTPException
from pydantic import BaseModel, Field
from app.memory.service import memory_service

from app.ai_os.models import AIOSResult
from app.runtime.models import DesktopAppRequest
from app.runtime.models import DesktopAppResponse
from app.runtime.models import DesktopStateResponse
from app.runtime.models import RuntimeModelSelectRequest
from app.runtime.models import RuntimeModelSelectResponse
from app.runtime.models import RuntimeModelHealthResponse
from app.runtime.models import RuntimeModelsResponse
from app.runtime.models import RuntimeProfileSelectRequest
from app.runtime.models import ProjectWorkspaceSelectRequest
from app.runtime.models import VisionAnalyzeRequest
from app.runtime.models import VisionAnalyzeResponse
from app.runtime.models import VoiceCommandRequest
from app.runtime.models import WorkflowCreateRequest
from app.runtime.models import WorkflowRunRequest
from app.runtime.models import LearnedRuleDecisionRequest
from app.runtime.models import KnowledgeEntityRequest
from app.runtime.models import KnowledgeEdgeRequest
from app.runtime.models import BrowserObservationRequest
from app.runtime.models import ContextPayload
from app.runtime.models import SandboxPreviewRequest
from app.runtime.models import CouncilRequest
from app.runtime.models import HandoffRequest
from app.runtime.service import runtime_service
from app.runtime.intelligence import intelligence_store
from app.ai_os.service import ai_os_service
from app.evaluation import evaluation_service
from app.runtime.advanced import advanced_runtime_service
from app.multi_agent import AgentTask, multi_agent_orchestrator
from app.permissions import audit_log
from app.privacy import privacy_service
from app.voice import asr_service
from app.rules.learner import rule_learner
from app.runtime.workspaces import workspace_service

router = APIRouter()


class VoiceCorrectionRequest(BaseModel):
    heard: str = Field(min_length=1, max_length=200)
    correct: str = Field(min_length=1, max_length=200)
    approved: bool = False


@router.post("/voice/corrections")
async def runtime_save_voice_correction(data: VoiceCorrectionRequest):
    if not data.approved:
        raise HTTPException(status_code=403, detail="Owner confirmation required")
    heard, correct = data.heard.strip(), data.correct.strip()
    if not heard or not correct or heard == correct:
        raise HTTPException(status_code=400, detail="Provide distinct non-empty terms")
    memory = memory_service.remember(
        f"ถ้าได้ยิน {heard} ให้เข้าใจว่าเป็น {correct}",
        tags=["asr_correction", "user_feedback"],
        metadata={"memory_type": "asr_correction", "heard": heard, "correct": correct,
                  "source": "owner_confirmed_dictionary", "verified": True},
    )
    return {"ok": True, "id": memory.id}


@router.get("/projects")
async def runtime_projects():
    return workspace_service.state()


@router.post("/projects/select")
async def runtime_select_project(data: ProjectWorkspaceSelectRequest):
    try:
        return workspace_service.select(data.path, approved=data.approved)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/projects/clear")
async def runtime_clear_project(data: ProjectWorkspaceSelectRequest):
    try:
        return workspace_service.select("", approved=data.approved)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@router.post("/voice/transcribe")
async def runtime_voice_transcribe(request: Request):
    content_type = request.headers.get("content-type", "audio/wav").split(";", 1)[0]
    if content_type == "application/json":
        payload = await request.json()
        try:
            audio = base64.b64decode(str(payload.get("audio_base64") or ""), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(status_code=400, detail="Invalid base64 audio") from exc
        content_type = str(payload.get("content_type") or "audio/wav")
    else:
        audio = await request.body()
    if not audio or len(audio) > 12 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Audio must be between 1 byte and 12 MB")
    try:
        return await asr_service.transcribe(audio, content_type)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"ASR unavailable: {exc}") from exc


@router.get("/workflows")
async def runtime_workflows():
    return {"workflows": intelligence_store.workflows()}


@router.post("/workflows")
async def runtime_create_workflow(data: WorkflowCreateRequest):
    if not data.name.strip() or not data.steps:
        raise HTTPException(status_code=400, detail="Workflow needs a name and at least one step")
    return intelligence_store.save_workflow(data.name.strip(), data.steps, data.trigger)


@router.post("/workflows/{workflow_id}/run")
async def runtime_run_workflow(workflow_id: str, data: WorkflowRunRequest):
    if not data.approved:
        raise HTTPException(status_code=403, detail="Workflow execution requires explicit approval")
    workflow = next((item for item in intelligence_store.workflows() if item["id"] == workflow_id), None)
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")
    results = []
    for step in workflow["steps"]:
        command = str(step.get("command") or "").strip()
        if not command:
            continue
        result = await ai_os_service.run_text(command, checkpoint=True, source="workflow")
        results.append(result.model_dump(mode="json"))
        if not result.ok:
            break
    return {"workflow_id": workflow_id, "ok": bool(results) and all(item["ok"] for item in results), "results": results}


@router.get("/evaluation")
async def runtime_evaluation():
    routing = evaluation_service.run()
    return {
        **routing,
        "routing": routing,
        "project": evaluation_service.run_project(workspace_service.state().get("current") or "."),
    }


@router.get("/timeline")
async def runtime_timeline(query: str = "", limit: int = 100):
    return {"events": intelligence_store.timeline(min(max(limit, 1), 500), query)}


@router.get("/learned-rules")
async def runtime_learned_rules(status: str | None = None):
    return {"rules": intelligence_store.learned_rules(status=status)}


@router.post("/learned-rules/{rule_id}/decision")
async def runtime_decide_learned_rule(rule_id: str, data: LearnedRuleDecisionRequest):
    try:
        return rule_learner.decide(rule_id, data.approved)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/attention")
async def runtime_attention(data: ContextPayload):
    return advanced_runtime_service.attention_policy(data.context)


@router.post("/proactive")
async def runtime_proactive(data: ContextPayload):
    return advanced_runtime_service.proactive(data.context)


@router.get("/diagnostics")
async def runtime_diagnostics():
    return advanced_runtime_service.diagnostics()


@router.get("/audit")
async def runtime_audit(limit: int = 100):
    events = audit_log.events()[-min(max(limit, 1), 500):]
    return {"events": [privacy_service.redact(event.model_dump(mode="json")) for event in reversed(events)]}


@router.post("/sandbox/preview")
async def runtime_sandbox_preview(data: SandboxPreviewRequest):
    return advanced_runtime_service.sandbox_preview(data.goal, data.actions)


@router.post("/handoff")
async def runtime_handoff(data: HandoffRequest):
    return advanced_runtime_service.handoff(data.state)


@router.post("/council")
async def runtime_council(data: CouncilRequest):
    prompts = data.prompts or [
        f"Act as a planner. Propose a safe plan for: {data.goal}",
        f"Act as a researcher. Identify evidence and uncertainty for: {data.goal}",
        f"Act as a critic. Identify risks and missing checks for: {data.goal}",
    ]
    tasks = [AgentTask(title=f"council-{index + 1}", prompt=prompt) for index, prompt in enumerate(prompts[:4])]
    return await multi_agent_orchestrator.run(data.goal, tasks, verify=True)


@router.get("/knowledge")
async def runtime_knowledge(query: str = ""):
    return intelligence_store.graph(query)


@router.post("/knowledge/entities")
async def runtime_knowledge_entity(data: KnowledgeEntityRequest):
    return intelligence_store.upsert_entity(data.name, data.kind, data.properties)


@router.post("/knowledge/edges")
async def runtime_knowledge_edge(data: KnowledgeEdgeRequest):
    return intelligence_store.link(data.source_id, data.relation, data.target_id, data.properties)


@router.post("/browser/observe")
async def runtime_browser_observe(data: BrowserObservationRequest):
    text = data.text.lower()
    goal_terms = [word for word in data.goal.lower().split() if len(word) > 2]
    matched = [word for word in goal_terms if word in text or word in data.title.lower()]
    step_count = len(data.actions_taken)
    done = bool(goal_terms) and len(matched) >= max(1, len(goal_terms) // 2)
    if done:
        next_action = None
        reason = "The page contains enough evidence for the requested goal."
    elif step_count >= data.max_steps:
        next_action = None
        reason = "Step limit reached; human review is required."
    else:
        next_action = {"type": "browser.extract_page", "input": {"url": data.url}}
        reason = "More page evidence is needed before declaring success."
    return {"done": done, "verified": done, "matched_terms": matched, "next_action": next_action,
            "reason": reason, "step": step_count, "max_steps": data.max_steps}


@router.get(
    "/models",
    response_model=RuntimeModelsResponse,
)
async def runtime_models():
    return runtime_service.models()


@router.post(
    "/models/select",
    response_model=RuntimeModelSelectResponse,
)
async def runtime_select_model(
    data: RuntimeModelSelectRequest,
):
    try:
        return runtime_service.select_model(data.provider, data.model)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/models/profile",
    response_model=RuntimeModelSelectResponse,
)
async def runtime_select_profile(
    data: RuntimeProfileSelectRequest,
):
    try:
        return runtime_service.select_profile(data.profile)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/models/health",
    response_model=RuntimeModelHealthResponse,
)
async def runtime_model_health():
    return await runtime_service.model_health()


@router.get(
    "/desktop",
    response_model=DesktopStateResponse,
)
async def runtime_desktop_state():
    return await runtime_service.desktop_state()


@router.post(
    "/desktop/open",
    response_model=DesktopAppResponse,
)
async def runtime_open_app(
    data: DesktopAppRequest,
):
    try:
        return await runtime_service.open_app(data.app, data.approved)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/desktop/close",
    response_model=DesktopAppResponse,
)
async def runtime_close_app(
    data: DesktopAppRequest,
):
    try:
        return await runtime_service.close_app(data.app, data.approved)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/voice/command",
    response_model=AIOSResult,
)
async def runtime_voice_command(
    data: VoiceCommandRequest,
):
    try:
        return await runtime_service.run_voice_command(
            data.transcript,
            checkpoint=data.checkpoint,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/vision/analyze",
    response_model=VisionAnalyzeResponse,
)
async def runtime_vision_analyze(
    data: VisionAnalyzeRequest,
):
    try:
        return await runtime_service.analyze_vision(
            data.image_data,
            data.gesture_hint,
            data.source,
            local_only=data.local_only,
        )
    except Exception as exc:
        return VisionAnalyzeResponse(
            ok=False,
            source=data.source,
            gesture=data.gesture_hint or "unknown",
            summary=f"Vision analysis failed safely: {exc}",
            safety="No action was taken. Try another image or reduce the image size.",
            frame={
                "received": bool(data.image_data),
                "error": str(exc),
            },
            suggestions=[
                "Retry with a smaller PNG or JPEG.",
                "Use text context if the image cannot be decoded locally.",
            ],
        )
