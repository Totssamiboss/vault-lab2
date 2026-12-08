"""Service for persisting structured audit events to the database."""

from typing import Any

from sqlalchemy.orm import Session
from starlette.requests import Request

from app.models.audit_event import AuditEvent

FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "password",
        "hashed_password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "pepper",
        "jwt",
    }
)


def _validate_metadata(metadata: dict[str, Any] | None) -> None:
    """Ensure sensitive secrets are never written to audit metadata."""
    if not metadata:
        return
    lowered = {str(key).lower() for key in metadata.keys()}
    forbidden = FORBIDDEN_METADATA_KEYS & lowered
    if forbidden:
        raise ValueError(f"Audit metadata must not contain secrets: {sorted(forbidden)}")


def extract_request_meta(request: Request | None) -> tuple[str | None, str | None]:
    """Extract client IP and User-Agent from a Starlette/FastAPI request."""
    if request is None:
        return None, None
    ip = request.client.host if request.client else None
    user_agent = request.headers.get("user-agent")
    return ip, user_agent


def write_event(
    db: Session,
    event_type: str,
    *,
    actor_id: int | None = None,
    client_id: str | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    metadata: dict[str, Any] | None = None,
    commit: bool = True,
) -> AuditEvent:
    """Record a business/security audit event in audit_events."""
    _validate_metadata(metadata)

    event = AuditEvent(
        event_type=event_type,
        actor_id=actor_id,
        client_id=client_id,
        ip=ip,
        user_agent=user_agent,
        metadata_json=metadata,
    )
    db.add(event)
    if commit:
        db.commit()
        db.refresh(event)
    return event
