from app.agent.prompts.execution_summary import (
    execution_summary_prompt,
)


def test_execution_summary_prompt():

    prompt = execution_summary_prompt.build("[SUCCESS] Opened Chrome")

    assert "Opened Chrome" in prompt

    assert "Reply" in prompt
