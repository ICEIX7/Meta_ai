from app.planner.prompt import planner_prompt


def test_planner_prompt():

    prompt = planner_prompt.system()

    assert "Planner of AI OS" in prompt

    assert "Return JSON only" in prompt
