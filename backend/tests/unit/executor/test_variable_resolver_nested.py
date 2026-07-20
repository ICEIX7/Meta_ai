from app.executor.context import ExecutionContext
from app.executor.resolver import VariableResolver


def test_nested_dict():

    context = ExecutionContext()

    context.set(
        "browser.active_tab",
        "https://google.com",
    )

    resolver = VariableResolver(context)

    result = resolver.resolve(
        {
            "request": {
                "url": "${browser.active_tab}",
            }
        }
    )

    assert result["request"]["url"] == "https://google.com"


def test_nested_list():

    context = ExecutionContext()

    context.set(
        "summary",
        "Hello",
    )

    resolver = VariableResolver(context)

    result = resolver.resolve(
        {
            "messages": [
                {
                    "content": "${summary}",
                }
            ]
        }
    )

    assert result["messages"][0]["content"] == "Hello"
