from app.executor.context import ExecutionContext
from app.executor.resolver import VariableResolver


def test_resolve_variable():

    context = ExecutionContext()

    context.set(
        "browser.tabs",
        [
            "google",
            "facebook",
        ],
    )

    resolver = VariableResolver(
        context,
    )

    result = resolver.resolve(
        {
            "tabs": "${browser.tabs}",
        }
    )

    assert result == {
        "tabs": [
            "google",
            "facebook",
        ],
    }


def test_resolve_plain_value():

    context = ExecutionContext()

    resolver = VariableResolver(
        context,
    )

    result = resolver.resolve(
        {
            "url": "https://google.com",
        }
    )

    assert result == {
        "url": "https://google.com",
    }


def test_missing_variable():

    context = ExecutionContext()

    resolver = VariableResolver(
        context,
    )

    result = resolver.resolve(
        {
            "tabs": "${missing}",
        }
    )

    assert result == {
        "tabs": None,
    }
