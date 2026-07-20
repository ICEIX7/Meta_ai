import pytest
from fastapi import HTTPException

from app.auth.service import AuthService


def test_auth_service_can_signup_signin_and_load_current_user(tmp_path):
    service = AuthService(tmp_path / "auth.sqlite3")

    token, user = service.signup(
        email="Owner@AI-OS.local",
        password="strong-password",
        name="Owner",
    )

    assert user.email == "owner@ai-os.local"
    assert user.name == "Owner"
    assert service.current_user(token).id == user.id

    signin_token, signin_user = service.signin(
        email="owner@ai-os.local",
        password="strong-password",
    )

    assert signin_token != token
    assert signin_user == user


def test_auth_service_rejects_duplicate_email(tmp_path):
    service = AuthService(tmp_path / "auth.sqlite3")
    service.signup("user@example.com", "strong-password")

    with pytest.raises(HTTPException) as exc:
        service.signup("USER@example.com", "strong-password")

    assert exc.value.status_code == 409


def test_auth_service_rejects_bad_password(tmp_path):
    service = AuthService(tmp_path / "auth.sqlite3")
    service.signup("user@example.com", "strong-password")

    with pytest.raises(HTTPException) as exc:
        service.signin("user@example.com", "wrong")

    assert exc.value.status_code == 401
