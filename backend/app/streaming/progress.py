from collections.abc import Awaitable, Callable
from contextvars import ContextVar, Token
from typing import Any


ProgressReporter = Callable[[str, str, str, str], Awaitable[None]]
_reporter: ContextVar[ProgressReporter | None] = ContextVar("niva_progress_reporter", default=None)


def set_progress_reporter(reporter: ProgressReporter) -> Token:
    return _reporter.set(reporter)


def reset_progress_reporter(token: Token) -> None:
    _reporter.reset(token)


async def report_progress(step_id: str, label: str, detail: str = "", status: str = "running") -> None:
    reporter = _reporter.get()
    if reporter is not None:
        await reporter(step_id, label, detail, status)
