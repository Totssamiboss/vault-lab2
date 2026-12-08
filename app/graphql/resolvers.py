"""Ariadne GraphQL query, mutation, and type resolvers."""

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from ariadne import MutationType, ObjectType, QueryType, ScalarType, convert_kwargs_to_snake_case
from graphql import GraphQLError
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit.events import ClientEvents, UserEvents
from app.audit.service import extract_request_meta, write_event
from app.auth.schemas import Credentials
from app.auth.service import EmailAlreadyExistsError, register_user_account
from app.core.passwords import WeakPasswordError
from app.models.audit_event import AuditEvent
from app.models.oauth_client import OAuthClient
from app.models.user import User

query = QueryType()
mutation = MutationType()
user_type = ObjectType("User")
client_type = ObjectType("Client")
audit_event_type = ObjectType("AuditEvent")
json_scalar = ScalarType("JSON")


def format_utc_iso(value: datetime | str) -> str:
    """Format a datetime as an explicit UTC ISO-8601 string with Z suffix."""
    if isinstance(value, str):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z")


for _obj_type in (user_type, client_type, audit_event_type):
    _obj_type.set_field("createdAt", lambda obj, _info: format_utc_iso(obj.created_at))


@json_scalar.serializer
def serialize_json(value: Any) -> Any:
    """Serialize JSON scalar values directly."""
    return value


@audit_event_type.field("metadata")
def resolve_audit_metadata(obj: AuditEvent, _info: Any) -> dict[str, Any] | None:
    """Map AuditEvent.metadata_json ORM column to GraphQL metadata field."""
    return obj.metadata_json


@query.field("me")
def resolve_me(_obj: Any, info: Any) -> User:
    """Return currently authenticated user."""
    return info.context["user"]


@query.field("users")
def resolve_users(
    _obj: Any,
    info: Any,
    search: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[User]:
    """Return users with optional case-insensitive email search and pagination."""
    db: Session = info.context["db"]
    safe_limit = max(1, min(limit, 100))
    safe_offset = max(0, offset)

    stmt = select(User).order_by(User.id.asc())
    if search and search.strip():
        stmt = stmt.where(User.email.ilike(f"%{search.strip()}%"))

    stmt = stmt.offset(safe_offset).limit(safe_limit)
    return list(db.scalars(stmt).all())


@query.field("clients")
def resolve_clients(_obj: Any, info: Any) -> list[OAuthClient]:
    """Return all registered OAuth clients ordered newest first."""
    db: Session = info.context["db"]
    stmt = select(OAuthClient).order_by(OAuthClient.created_at.desc(), OAuthClient.id.desc())
    return list(db.scalars(stmt).all())


@query.field("auditEvents")
@convert_kwargs_to_snake_case
def resolve_audit_events(
    _obj: Any,
    info: Any,
    event_type: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[AuditEvent]:
    """Return audit events optionally filtered by eventType, newest first."""
    db: Session = info.context["db"]
    safe_limit = max(1, min(limit, 100))
    safe_offset = max(0, offset)

    stmt = select(AuditEvent).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
    if event_type and event_type.strip():
        stmt = stmt.where(AuditEvent.event_type == event_type.strip())

    stmt = stmt.offset(safe_offset).limit(safe_limit)
    return list(db.scalars(stmt).all())


@mutation.field("registerUser")
def resolve_register_user(_obj: Any, info: Any, email: str, password: str) -> dict[str, str]:
    """Register a new user via GraphQL and return an access token pair."""
    db: Session = info.context["db"]
    ip, user_agent = extract_request_meta(info.context.get("request"))

    try:
        creds = Credentials(email=email, password=password)
        _, token = register_user_account(
            db,
            email=creds.email,
            password=creds.password,
            ip=ip,
            user_agent=user_agent,
        )
    except ValidationError as exc:
        raise GraphQLError("Invalid email format") from exc
    except (EmailAlreadyExistsError, WeakPasswordError) as exc:
        raise GraphQLError(str(exc)) from exc

    return {"access_token": token, "token_type": "bearer"}


@mutation.field("createClient")
@convert_kwargs_to_snake_case
def resolve_create_client(
    _obj: Any,
    info: Any,
    name: str,
    is_confidential: bool = False,
) -> OAuthClient:
    """Create a new OAuth client metadata entry and write an audit event."""
    db: Session = info.context["db"]
    actor: User = info.context["user"]
    ip, user_agent = extract_request_meta(info.context.get("request"))

    clean_name = name.strip()
    if not clean_name:
        raise GraphQLError("Client name cannot be empty")

    client = OAuthClient(
        client_id=str(uuid4()),
        name=clean_name,
        is_confidential=bool(is_confidential),
        redirect_uris=[],
    )
    db.add(client)
    db.flush()

    write_event(
        db,
        ClientEvents.CREATED,
        actor_id=actor.id,
        client_id=client.client_id,
        ip=ip,
        user_agent=user_agent,
        metadata={"name": client.name, "is_confidential": client.is_confidential},
        commit=True,
    )
    db.refresh(client)
    return client


@mutation.field("disableUser")
@convert_kwargs_to_snake_case
def resolve_disable_user(_obj: Any, info: Any, user_id: str) -> User:
    """Deactivate a user account and record an audit event."""
    db: Session = info.context["db"]
    actor: User = info.context["user"]
    ip, user_agent = extract_request_meta(info.context.get("request"))

    try:
        target_id = int(user_id)
    except (TypeError, ValueError) as exc:
        raise GraphQLError("Invalid user ID") from exc

    target = db.get(User, target_id)
    if target is None:
        raise GraphQLError("User not found")

    target.is_active = False
    write_event(
        db,
        UserEvents.DISABLED,
        actor_id=actor.id,
        ip=ip,
        user_agent=user_agent,
        metadata={"target_user_id": target.id, "email": target.email},
        commit=True,
    )
    db.refresh(target)
    return target
