__all__ = [
    "runtime_service",
]


def __getattr__(name):
    if name == "runtime_service":
        from app.runtime.service import runtime_service
        return runtime_service
    raise AttributeError(name)
