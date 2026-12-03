"""Direct Canva OAuth and API access. Credentials never leave the backend."""
import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode, urlparse

import httpx
from app.config.settings import settings

API = "https://api.canva.com/rest/v1"
SCOPES = "design:meta:read design:content:read design:content:write"


class CanvaService:
    def __init__(self, token_path=None, transport=None):
        self.transport = transport
        self.token_path = Path(token_path or Path(__file__).resolve().parents[2] / "data" / "canva-token.json")
        self.pending = {}
        self.lock = asyncio.Lock()

    def _tokens(self):
        try:
            return json.loads(self.token_path.read_text())
        except (FileNotFoundError, ValueError):
            return {}

    def status(self):
        return {"configured": bool(settings.canva_client_id and settings.canva_client_secret),
                "connected": bool(self._tokens().get("refresh_token")), "connection_verified": False,
                "generation_enabled": settings.canva_generation_enabled,
                "redirect_uri": settings.canva_redirect_uri}

    def begin(self):
        if not self.status()["configured"]:
            raise ValueError("Canva Client ID and Client Secret are not configured")
        redirect = urlparse(settings.canva_redirect_uri)
        if redirect.scheme != "http" or redirect.hostname not in {"127.0.0.1", "localhost", "::1"} or redirect.path != "/integrations/canva/callback":
            raise ValueError("Canva callback must be the configured local loopback endpoint")
        now = time.monotonic()
        self.pending = {key: value for key, value in self.pending.items() if value["expires"] > now}
        if len(self.pending) >= 8:
            raise ValueError("Too many pending Canva authorizations; wait before retrying")
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        self.pending[state] = {"verifier": verifier, "expires": now + 600, "redirect": settings.canva_redirect_uri}
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        return {"url": "https://www.canva.com/api/oauth/authorize?" + urlencode({
            "client_id": settings.canva_client_id, "redirect_uri": settings.canva_redirect_uri,
            "scope": SCOPES, "response_type": "code", "code_challenge_method": "S256",
            "code_challenge": challenge, "state": state})}

    def _save(self, tokens):
        if not tokens.get("access_token") or not tokens.get("refresh_token"):
            raise RuntimeError("Canva returned incomplete credentials")
        tokens = {key: tokens[key] for key in ("access_token", "refresh_token", "expires_in") if key in tokens}
        tokens["expires_at"] = time.time() + float(tokens.get("expires_in", 3600))
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(dir=self.token_path.parent, prefix=".canva-")
        try:
            with os.fdopen(fd, "w") as stream:
                json.dump(tokens, stream)
            os.replace(name, self.token_path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    async def _token_request(self, data):
        async with httpx.AsyncClient(timeout=20, follow_redirects=False, transport=self.transport) as client:
            response = await client.post(API + "/oauth/token", data=data,
                auth=(settings.canva_client_id, settings.canva_client_secret))
        if response.status_code != 200:
            raise RuntimeError(f"Canva authorization failed (HTTP {response.status_code}); reconnect your account")
        tokens = response.json()
        self._save(tokens)
        return tokens["access_token"]

    async def callback(self, code, state):
        # Consume state before exchanging the code, preventing replay or parallel callbacks.
        match = next((key for key in self.pending if hmac.compare_digest(key.encode(), state.encode())), None)
        pending = self.pending.pop(match, None) if match else None
        if not pending or pending["expires"] <= time.monotonic() or not code:
            raise ValueError("Canva authorization expired or state is invalid")
        async with self.lock:
            await self._token_request({"grant_type": "authorization_code", "code": code,
                "code_verifier": pending["verifier"], "redirect_uri": pending["redirect"]})

    async def _access(self):
        async with self.lock:
            tokens = self._tokens()
            if not tokens.get("refresh_token"):
                raise ValueError("Connect your Canva account first")
            if tokens.get("expires_at", 0) > time.time() + 60:
                return tokens["access_token"]
            return await self._token_request({"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"]})

    async def request(self, method, path, **kwargs):
        token = await self._access()
        async with httpx.AsyncClient(timeout=30, follow_redirects=False, transport=self.transport) as client:
            response = await client.request(method, API + path, headers={"Authorization": "Bearer " + token}, **kwargs)
        if response.status_code >= 300:
            raise RuntimeError(f"Canva HTTP {response.status_code}; check account permissions, capabilities or quota")
        return response.json()

    @staticmethod
    def identifier(value):
        value = str(value or "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", value):
            raise ValueError("Invalid Canva design or job identifier")
        return value

    async def generate(self, brief, approved=False):
        if approved is not True:
            raise PermissionError("Sending a brief to Canva and consuming AI credits requires owner approval")
        if not settings.canva_generation_enabled:
            raise ValueError("Canva generation is a preview capability; enable it only for an eligible developer integration")
        if not isinstance(brief, str) or not 1 <= len(brief.strip()) <= 5000:
            raise ValueError("Canva brief must contain 1-5000 characters")
        data = await self.request("POST", "/generations", json={"brief": brief.strip(),
            "design_type": {"type": "preset", "name": "presentation"}})
        job = data.get("job") or {}
        job_id = self.identifier(job.get("id"))
        return {"ok": True, "job_id": job_id, "status": job.get("status", "in_progress"),
                "design_created": False, "next_action": "canva.generation_status"}

    async def generation_status(self, job_id):
        data = await self.request("GET", "/generations/" + self.identifier(job_id))
        job = data.get("job") or {}
        design = (job.get("result") or {}).get("design") or {}
        complete = job.get("status") == "success" and bool(design.get("id"))
        valid = job.get("status") in {"in_progress", "success", "failed"}
        if not valid or job.get("status") == "success" and not complete:
            raise RuntimeError("Canva job returned no verifiable design result")
        return {"ok": job.get("status") != "failed", "status": job.get("status"),
                "job_id": job_id, "design_created": complete, "design": design if complete else None,
                "error": "Canva generation failed" if job.get("status") == "failed" else None}

    async def disconnect(self):
        async with self.lock:
            tokens = self._tokens()
            if tokens.get("refresh_token"):
                async with httpx.AsyncClient(timeout=20, follow_redirects=False, transport=self.transport) as client:
                    response = await client.post(API + "/oauth/revoke", data={"token": tokens["refresh_token"]},
                        auth=(settings.canva_client_id, settings.canva_client_secret))
                if response.status_code not in {200, 204}:
                    raise RuntimeError("Canva revocation failed; connection was retained for retry")
            self.token_path.unlink(missing_ok=True)
            self.pending.clear()
        return {"connected": False}


canva_service = CanvaService()
