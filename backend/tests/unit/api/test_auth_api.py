import pytest

from app.api import auth as auth_module
from app.auth.models import AuthSigninRequest
from app.auth.models import AuthSignupRequest
from app.auth.service import AuthService


@pytest.mark.asyncio
async def test_auth_api_signup_me_and_signout(monkeypatch, tmp_path):
    service = AuthService(tmp_path / "auth.sqlite3")
    monkeypatch.setattr(auth_module, "auth_service", service)

    response = await auth_module.signup(
        AuthSignupRequest(
            email="user@example.com",
            password="strong-password",
            name="User",
        )
    )

    assert response.user.email == "user@example.com"

    me = await auth_module.me(response.token)
    assert me.id == response.user.id

    signout = await auth_module.signout(response.token)
    assert signout.message == "Signed out."


@pytest.mark.asyncio
async def test_auth_api_signin_returns_session(monkeypatch, tmp_path):
    service = AuthService(tmp_path / "auth.sqlite3")
    service.signup("user@example.com", "strong-password", "User")
    monkeypatch.setattr(auth_module, "auth_service", service)

    response = await auth_module.signin(
        AuthSigninRequest(
            email="user@example.com",
            password="strong-password",
        )
    )

    assert response.token
    assert response.user.name == "User"
