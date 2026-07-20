from fastapi import APIRouter
from fastapi import Depends
from fastapi import Header
from fastapi import HTTPException
from fastapi import status

from app.auth.models import AuthMessage
from app.auth.models import AuthResponse
from app.auth.models import AuthSigninRequest
from app.auth.models import AuthSignupRequest
from app.auth.models import AuthUser
from app.auth.service import auth_service

router = APIRouter()


def bearer_token(
    authorization: str | None = Header(default=None),
) -> str:
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authorization token.",
        )

    scheme, _, token = authorization.partition(" ")

    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header.",
        )

    return token


@router.post(
    "/signup",
    response_model=AuthResponse,
)
async def signup(
    data: AuthSignupRequest,
):
    token, user = auth_service.signup(
        email=data.email,
        password=data.password,
        name=data.name,
    )
    return AuthResponse(
        token=token,
        user=user,
    )


@router.post(
    "/signin",
    response_model=AuthResponse,
)
async def signin(
    data: AuthSigninRequest,
):
    token, user = auth_service.signin(
        email=data.email,
        password=data.password,
    )
    return AuthResponse(
        token=token,
        user=user,
    )


@router.get(
    "/me",
    response_model=AuthUser,
)
async def me(
    token: str = Depends(bearer_token),
):
    return auth_service.current_user(token)


@router.post(
    "/signout",
    response_model=AuthMessage,
)
async def signout(
    token: str = Depends(bearer_token),
):
    auth_service.signout(token)
    return AuthMessage(
        message="Signed out.",
    )
