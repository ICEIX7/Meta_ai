"""Request-scoped draft output; never an authorization or verified result."""
from contextvars import ContextVar

response_reporter = ContextVar("response_reporter", default=None)


async def report_response(event, text=""):
    reporter = response_reporter.get()
    if reporter is not None:
        await reporter(event, text)
