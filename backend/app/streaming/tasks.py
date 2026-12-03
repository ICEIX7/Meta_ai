"""Bounded jobs with optional durable, non-replaying recovery."""
import asyncio
from copy import deepcopy
import time
import uuid
from app.streaming.progress import set_progress_reporter, reset_progress_reporter
from app.executor.safety import RunScope, run_scope
from app.llm.local_queue import inference_priority

ACTIVE = {"queued", "running", "cancelling"}


class TaskManager:
    def __init__(self, runner, *, timeout=600, max_active=8, journal=None):
        self.runner, self.timeout, self.max_active = runner, timeout, max_active
        self.jobs = {}
        self.journal, self.restored, self.closed = journal, False, False

    def _restore(self):
        if self.restored:
            return
        rows = self.journal.load() if self.journal else []
        for row in rows:
            if row['status'] in ACTIVE:
                row.update(status='needs_attention', recovered=True,
                           error='งานเดิมหยุดก่อนยืนยันผล ต้องตรวจสิ่งที่ทำไปแล้ว ไม่เริ่มซ้ำอัตโนมัติค่ะ')
            row.update(updated=time.monotonic(), task=None, scope=RunScope(row['id'], cancelled=True))
            self.jobs[row['id']] = row
            self._save(row)
        self.restored = True

    def _save(self, job, strict=False):
        try:
            if self.journal:
                self.journal.save(self.public(job))
            return True
        except Exception:
            job.update(status='needs_attention', error='บันทึกสถานะงานไม่ได้ ต้องตรวจผลก่อนทำต่อค่ะ')
            if strict:
                raise ValueError(job['error']) from None
            return False

    def submit(self, command, context, checkpoint=False):
        if self.closed:
            raise ValueError('ระบบกำลังปิด ไม่เริ่มงานใหม่ค่ะ')
        self._restore()
        active = [job for job in self.jobs.values() if job["status"] in ACTIVE]
        if len(active) >= self.max_active:
            raise ValueError("มีงานพร้อมกันครบจำนวนแล้ว กรุณารอหรือยกเลิกงานเดิม")
        task_id = str(context.get("context_task_id") or "")[:100]
        if not task_id:
            raise ValueError("ต้องระบุแชตของงาน")
        if any(job['chat_id']==task_id and job.get('recovered') and job['status']=='needs_attention' for job in self.jobs.values()):
            raise ValueError('แชตนี้มีงานที่กู้คืนและยังไม่ทราบผล ต้องตรวจผลเดิมก่อน ไม่เริ่มซ้ำค่ะ')
        if any(job["chat_id"] == task_id for job in active):
            raise ValueError("แชตนี้มีงานเบื้องหลังอยู่แล้ว")
        for key, job in list(self.jobs.items()):
            if job["status"] not in ACTIVE and not job.get('recovered') and (len(self.jobs) >= 32 or time.monotonic() - job["updated"] > 3600):
                del self.jobs[key]
                if self.journal:self.journal.delete(key)
        if len(self.jobs) >= 64:
            raise ValueError('ประวัติงานครบขอบเขตแล้ว กรุณาตรวจงานที่ค้างก่อนค่ะ')
        key = str(uuid.uuid4())
        job = {"id": key, "chat_id": task_id, "command": command[:500], "status": "queued",
               "result": None, "error": None, "updated": time.monotonic(), "task": None}
        self.jobs[key] = job
        job["scope"] = RunScope(key, str(context.get("project_workspace") or ""))
        self._save(job, strict=True)
        job["task"] = asyncio.create_task(self._run(job, command, deepcopy(context), checkpoint))
        job["task"].add_done_callback(lambda task: self._settled(job, task))
        return self.public(job)

    async def _run(self, job, command, context, checkpoint):
        job["status"] = "running"
        if not self._save(job):
            return
        scope_token = run_scope.set(job["scope"])
        async def progress(step_id, label, detail, status):
            job["progress"] = {"step": str(step_id)[:100], "label": str(label)[:200], "detail": str(detail)[:2000], "status": str(status)[:30]}
        progress_token = set_progress_reporter(progress)
        priority_token = inference_priority.set(20)
        try:
            result = await asyncio.wait_for(self.runner(command, request_context=context,
                checkpoint=checkpoint, source="desktop-background-task"), self.timeout)
            if job["scope"].cancelled:
                job["status"] = "cancelled"
                return
            job["result"] = {"response": str(result.response or "")[:60000], "ok": result.ok, "verification": result.verification,
                             "error": result.error, "actions": [{"type": action.get("type"), "status": action.get("status")} for action in result.actions[:30]]}
            pending = any(action.get("status") == "pending_approval" for action in result.actions)
            desktop_pending = any(str(action.get("type", "")).startswith(("desktop.", "browser."))
                                  and action.get("status") not in {"success", "completed", "verified"}
                                  for action in result.actions)
            if result.error == "clarification_required" or pending or desktop_pending:
                job["status"] = "needs_attention"
            elif not result.ok:
                job["status"] = "failed"
            elif result.verification and result.verification.get("passed") is False:
                job["status"] = "needs_attention"
            else:
                job["status"] = "completed"
        except asyncio.CancelledError:
            job["status"] = "cancelled"
        except TimeoutError:
            job["status"], job["error"] = "failed", "งานเกินเวลาที่กำหนด 10 นาที"
        except Exception as exc:
            job["status"], job["error"] = "failed", str(exc)[:1000]
        finally:
            reset_progress_reporter(progress_token)
            inference_priority.reset(priority_token)
            run_scope.reset(scope_token)
            job["updated"] = time.monotonic()
            self._save(job)

    def _settled(self, job, task):
        if task.cancelled() or job["scope"].cancelled:
            job["status"] = "cancelled"
            job["updated"] = time.monotonic()
        self._save(job)

    @staticmethod
    def public(job):
        return {key: value for key, value in job.items() if key not in {"task", "updated", "scope"}}

    def list(self):
        self._restore()
        for key, job in list(self.jobs.items()):
            if job["status"] not in ACTIVE and not job.get('recovered') and time.monotonic() - job["updated"] > 3600:
                del self.jobs[key]
                if self.journal:self.journal.delete(key)
        return [self.public(job) for job in self.jobs.values()]

    def cancel(self, key):
        self._restore()
        job = self.jobs.get(key)
        if not job or job["status"] not in ACTIVE:
            return False
        if job["status"] == "cancelling":
            return True
        job["scope"].cancelled = True
        job["status"] = "cancelling"
        self._save(job)
        job["task"].cancel()
        return True

    def acknowledge_recovery(self, key, chat_id):
        self._restore()
        job = self.jobs.get(key)
        if not job or job['chat_id'] != chat_id or not job.get('recovered'):
            raise ValueError('ไม่พบงานกู้คืนในแชตนี้ค่ะ')
        job.update(recovered=False, recovery_acknowledged=True)
        try:
            self._save(job, strict=True)
        except ValueError:
            job.update(recovered=True, recovery_acknowledged=False)
            raise
        return self.public(job)

    async def close(self):
        self.closed=True
        tasks=[]
        for job in self.jobs.values():
            if job['status'] in ACTIVE and job.get('task'):
                self.cancel(job['id'])
                tasks.append(job['task'])
        if tasks:
            await asyncio.gather(*tasks,return_exceptions=True)
        if self.journal:self.journal.close()
