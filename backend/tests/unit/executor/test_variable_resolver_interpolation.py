from app.executor.context import ExecutionContext
from app.executor.resolver import VariableResolver


def test_interpolation():

    context = ExecutionContext()

    context.set(
        "browser.active_tab",
        "https://google.com",
    )

    resolver = VariableResolver(context)

    result = resolver.resolve(
        {
            "message": "Current page: ${browser.active_tab}",
        }
    )

    assert result["message"] == "Current page: https://google.com"


def test_multiple_variables():

    context = ExecutionContext()

    context.set(
        "host",
        "localhost",
    )

    context.set(
        "port",
        8000,
    )

    resolver = VariableResolver(context)

    result = resolver.resolve(
        {
            "url": "http://${host}:${port}",
        }
    )

    assert result["url"] == "http://localhost:8000"


def test_unknown_variable():

    context = ExecutionContext()

    resolver = VariableResolver(context)

    result = resolver.resolve(
        {
            "text": "Hello ${unknown}",
        }
    )

    # ถ้าไม่มี variable ให้คงข้อความเดิมไว้
    assert result["text"] == "Hello ${unknown}"
