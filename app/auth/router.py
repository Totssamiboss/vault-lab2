"""REST authentication router (/auth/*)."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.audit.service import extract_request_meta
from app.auth.schemas import Credentials, TokenResponse, UserMeResponse
from app.auth.service import (
    EmailAlreadyExistsError,
    InvalidCredentialsError,
    authenticate_user,
    register_user_account,
)
from app.core.deps import get_current_user
from app.core.passwords import WeakPasswordError
from app.db.session import get_db
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: Credentials,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a new user account and return an access token."""
    ip, user_agent = extract_request_meta(request)
    try:
        _, token = register_user_account(
            db,
            email=payload.email,
            password=payload.password,
            ip=ip,
            user_agent=user_agent,
        )
    except EmailAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except WeakPasswordError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: Credentials,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an existing user and return an access token."""
    ip, user_agent = extract_request_meta(request)
    try:
        _, token = authenticate_user(
            db,
            email=payload.email,
            password=payload.password,
            ip=ip,
            user_agent=user_agent,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserMeResponse)
def me(current_user: User = Depends(get_current_user)) -> UserMeResponse:
    """Return profile information for the currently authenticated user."""
    return UserMeResponse(
        id=current_user.id,
        email=current_user.email,
        is_admin=current_user.is_admin,
    )
