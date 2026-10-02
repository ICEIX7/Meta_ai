from app.evaluation.service import EvaluationService


def test_evaluation_suite_routes_core_commands():
    result = EvaluationService().run()
    assert result["score"] == 1.0
    assert result["passed"] == result["total"]
