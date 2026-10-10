def __getattr__(name):
    # Models can be imported by the rule learner while the router is loading.
    if name in {"IntentRouter", "intent_router"}:
        from app.intent.router import IntentRouter
        value = IntentRouter if name == "IntentRouter" else IntentRouter()
        globals()[name] = value
        return value
    raise AttributeError(name)
