from pydantic import BaseModel
from pydantic import Field
from pydantic import field_validator


class AuthUser(BaseModel):
    id: int
    email: str
    name: str


class AuthSignupRequest(BaseModel):
    email: str
    password: str = Field(min_length=8)
    name: str | None = None

    @field_validator("email")
    @classmethod
    def validate_email(
        cls,
        value: str,
    ) -> str:
        normalized = value.strip().lower()

        if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
            raise ValueError("Enter a valid email address.")

        return normalized


class AuthSigninRequest(BaseModel):
    email: str
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def validate_email(
        cls,
        value: str,
    ) -> str:
        return AuthSignupRequest.validate_email(value)


class AuthResponse(BaseModel):
    token: str
    user: AuthUser


class AuthMessage(BaseModel):
    message: str
