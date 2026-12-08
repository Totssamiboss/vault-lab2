"""Shared authentication business logic for REST and GraphQL."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.events import UserEvents
from app.audit.service import write_event
from app.core.jwt import create_access_token
from app.core.passwords import hash_password, validate_policy, verify_password
from app.models.user import User


class EmailAlreadyExistsError(ValueError):
    """Raised when attempting to register an email that already exists."""


class InvalidCredentialsError(ValueError):
    """Raised when login credentials are invalid or user is inactive."""


def normalize_email(email: str) -> str:
    """Normalize email address for consistent lookup and storage."""
    return email.strip().lower()


def register_user_account(
    db: Session,
    *,
    email: str,
    password: str,
    ip: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str]:
    """Validate password, create user, record audit event, and issue JWT."""
    normalized = normalize_email(email)

    existing = db.scalar(select(User).where(User.email == normalized))
    if existing is not None:
        raise EmailAlreadyExistsError("Email is already registered")

    validate_policy(password, user_inputs=[normalized])

    user = User(
        email=normalized,
        hashed_password=hash_password(password),
        is_active=True,
        is_admin=False,
    )
    db.add(user)
    db.flush()

    write_event(
        db,
        UserEvents.CREATED,
        actor_id=user.id,
        ip=ip,
        user_agent=user_agent,
        metadata={"email": user.email},
        commit=True,
    )
    db.refresh(user)

    token = create_access_token(sub=str(user.id))
    return user, token


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str]:
    """Verify credentials, record success/failure audit event, and issue JWT."""
    normalized = normalize_email(email)
    user = db.scalar(select(User).where(User.email == normalized))

    if user is None or not user.is_active or not verify_password(password, user.hashed_password):
        write_event(
            db,
            UserEvents.LOGIN_FAILURE,
            actor_id=user.id if user is not None else None,
            ip=ip,
            user_agent=user_agent,
            metadata={"email": normalized},
            commit=True,
        )
        raise InvalidCredentialsError("Invalid credentials")

    write_event(
        db,
        UserEvents.LOGIN_SUCCESS,
        actor_id=user.id,
        ip=ip,
        user_agent=user_agent,
        metadata={"email": user.email},
        commit=True,
    )

    token = create_access_token(sub=str(user.id))
    return user, token
