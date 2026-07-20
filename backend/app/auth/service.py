from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
from datetime import UTC
from datetime import datetime
from pathlib import Path

from fastapi import HTTPException
from fastapi import status

from app.auth.models import AuthUser


class AuthService:
    def __init__(
        self,
        db_path: Path | str | None = None,
    ):
        self.db_path = Path(db_path or "ai_os.sqlite3")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def signup(
        self,
        email: str,
        password: str,
        name: str | None = None,
    ) -> tuple[str, AuthUser]:
        normalized_email = self._normalize_email(email)
        display_name = (name or normalized_email.split("@")[0]).strip()
        salt, password_hash = self._hash_password(password)

        with self._connect() as connection:
            try:
                cursor = connection.execute(
                    """
                    INSERT INTO users (email, name, password_salt, password_hash, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        normalized_email,
                        display_name,
                        salt,
                        password_hash,
                        self._now(),
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An account with this email already exists.",
                ) from exc

            user = AuthUser(
                id=int(cursor.lastrowid),
                email=normalized_email,
                name=display_name,
            )

        return self._create_session(user), user

    def signin(
        self,
        email: str,
        password: str,
    ) -> tuple[str, AuthUser]:
        normalized_email = self._normalize_email(email)

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT id, email, name, password_salt, password_hash
                FROM users
                WHERE email = ?
                """,
                (normalized_email,),
            ).fetchone()

        if row is None or not self._verify_password(
            password,
            row["password_salt"],
            row["password_hash"],
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        user = self._row_to_user(row)
        return self._create_session(user), user

    def current_user(
        self,
        token: str,
    ) -> AuthUser:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT users.id, users.email, users.name
                FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token = ?
                """,
                (token,),
            ).fetchone()

        if row is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired session.",
            )

        return self._row_to_user(row)

    def signout(
        self,
        token: str,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM sessions WHERE token = ?",
                (token,),
            )

    def _init_db(
        self,
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
                )
                """
            )

    def _connect(
        self,
    ) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _create_session(
        self,
        user: AuthUser,
    ) -> str:
        token = secrets.token_urlsafe(32)

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO sessions (token, user_id, created_at)
                VALUES (?, ?, ?)
                """,
                (
                    token,
                    user.id,
                    self._now(),
                ),
            )

        return token

    def _hash_password(
        self,
        password: str,
    ) -> tuple[str, str]:
        salt = os.urandom(16).hex()
        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            210_000,
        ).hex()
        return salt, password_hash

    def _verify_password(
        self,
        password: str,
        salt: str,
        expected_hash: str,
    ) -> bool:
        actual_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt),
            210_000,
        ).hex()
        return hmac.compare_digest(actual_hash, expected_hash)

    def _normalize_email(
        self,
        email: str,
    ) -> str:
        return email.strip().lower()

    def _row_to_user(
        self,
        row: sqlite3.Row,
    ) -> AuthUser:
        return AuthUser(
            id=row["id"],
            email=row["email"],
            name=row["name"],
        )

    def _now(
        self,
    ) -> str:
        return datetime.now(UTC).isoformat()


auth_service = AuthService(
    Path("data") / "ai_os.sqlite3",
)
