"""Local capability token. Never publish it through an HTTP pairing endpoint."""
import hmac
import os
import secrets
from pathlib import Path

from starlette.responses import JSONResponse

TOKEN_PATH = Path(__file__).resolve().parents[2] / "data" / "api-token"
TRUSTED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000", "null"]


def api_token():
    configured = os.environ.get("NIVA_API_TOKEN", "").strip()
    if configured:
        return configured
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(TOKEN_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    os.chmod(TOKEN_PATH, 0o600)
    value = TOKEN_PATH.read_text().strip()
    if not value:
        raise RuntimeError("API pairing token is empty")
    return value


class LocalAPISecurity:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"]
        headers = {key.lower(): value.decode("latin1") for key, value in scope["headers"]}
        origin = headers.get(b"origin")
        # Editor endpoints keep their existing independent pairing credential.
        public = path in {"/health", "/health/", "/health/build"} or (
            path == "/integrations/canva/callback" and scope["method"] == "GET")
        editor = False
        if path.startswith("/editor/"):
            from app.editor.service import editor_context_service
            try:
                editor_context_service.authenticate(headers.get(b"x-niva-editor-token", ""))
                editor = True
            except (PermissionError, TypeError):
                pass
        preflight = scope["method"] == "OPTIONS" and origin in TRUSTED_ORIGINS
        supplied = headers.get(b"x-niva-api-token", "")
        authenticated = bool(supplied) and hmac.compare_digest(supplied.encode(), api_token().encode())
        if not (public or editor or preflight or authenticated):
            return await JSONResponse({"detail": "NIVA pairing required"}, status_code=401)(scope, receive, send)
        controls = {"/runtime/models/select", "/runtime/models/profile", "/runtime/projects/select", "/runtime/projects/clear", "/runtime/reviewer"}
        if scope["method"] in {"POST", "PATCH", "PUT", "DELETE"} and path in controls:
            return await self.app(scope, receive, send)
        from app.config.settings import isolated_settings
        with isolated_settings():
            return await self.app(scope, receive, send)
