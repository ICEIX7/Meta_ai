from dataclasses import dataclass

from app.intent import intent_router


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
            routed = intent_router.route(case.command, context=case.context or {})
            passed = routed.intent == case.expected_intent
            results.append({"name": case.name, "passed": passed, "expected": case.expected_intent,
                            "actual": routed.intent, "confidence": routed.confidence})
        passed = sum(1 for item in results if item["passed"])
        return {"passed": passed, "total": len(results), "score": round(passed / len(results), 3), "results": results}


evaluation_service = EvaluationService()
