__all__ = ["ASRService", "asr_service"]


def __getattr__(name):
    # Isolated native engines must not import the cloud ASR/memory stack.
    if name in __all__:
        from app.voice.asr import ASRService, asr_service
        return {"ASRService": ASRService, "asr_service": asr_service}[name]
    raise AttributeError(name)
