from dataclasses import dataclass
from time import perf_counter

from app.intent import intent_router
from app.project_intelligence.adapters import ProjectAdapterService


@dataclass(frozen=True)
class EvaluationCase:
    name: str
    command: str
    expected_intent: str
    context: dict | None = None


class EvaluationService:
    cases = (
        EvaluationCase("open-site", "เปิด youtube", "open_url"),
        EvaluationCase("web-search", "ค้นหา NIVA ใน google", "browser_search"),
        EvaluationCase("remember", "จำไว้ว่าฉันชอบ Typhoon", "remember"),
        EvaluationCase("desktop-risk", "เปิดแอป Terminal", "desktop_app"),
        EvaluationCase("page-summary", "สรุปหน้านี้", "browser_analyze", {"url": "https://example.com", "pageText": "Example"}),
        EvaluationCase("health-reference", "อาการไข้ควรทำอย่างไร", "medical_reference"),
        EvaluationCase("coding", "ช่วยแก้บั๊ก Python ใน repo นี้", "coding_task"),
        EvaluationCase("spreadsheet", "แก้ไฟล์ excel รายรับให้หน่อย", "spreadsheet_edit"),
        EvaluationCase("browser-control", "รีโหลดหน้าเว็บ", "browser_control"),
        EvaluationCase(
            "vision-attachment",
            "วิเคราะห์รูปที่แนบ",
            "vision_command",
            {"attachments": [{"path": "image.png", "type": "image/png"}]},
        ),
        EvaluationCase("biometric", "จำใบหน้าฉัน", "biometric_enroll"),
    )

    def run(self):
        results = []
        for case in self.cases:
            started = perf_counter()
            routed = intent_router.route(case.command, context=case.context or {})
            passed = routed.intent == case.expected_intent
            results.append({"name": case.name, "passed": passed, "expected": case.expected_intent,
                            "actual": routed.intent, "latency_ms": round((perf_counter() - started) * 1000, 3)})
        passed = sum(1 for item in results if item["passed"])
        return {"passed": passed, "total": len(results), "score": round(passed / len(results), 3), "errors": len(results) - passed,
                "scope": "intent-routing-only; not live microphone/browser/editor validation", "results": results}

    def run_project(self, workspace):
        adapters = ProjectAdapterService(workspace).detect()
        checks = [
            {"name": "project_detected", "passed": bool(adapters)},
            {"name": "test_command_available", "passed": any(item["commands"].get("test") for item in adapters)},
            {"name": "tools_available", "passed": all(
                all(item["available"].get(command[0], False) for command in item["commands"].values() if command)
                for item in adapters
            ) if adapters else False},
        ]
        passed = sum(1 for item in checks if item["passed"])
        return {"passed": passed, "total": len(checks), "score": round(passed / len(checks), 3),
                "adapters": adapters, "results": checks}


evaluation_service = EvaluationService()
