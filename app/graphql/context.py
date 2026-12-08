"""GraphQL per-request context builder."""

from typing import Any

from starlette.requests import Request

from app.core.deps import extract_bearer_token, resolve_user_from_token
from app.db.session import SessionLocal


def get_context_value(request: Request, data: Any = None) -> dict[str, Any]:
    """Create DB session and resolve optional authenticated user for each GraphQL request."""
    db = SessionLocal()
    if request is not None:
        request.state.db = db

    user = None
    if request is not None:
        token = extract_bearer_token(request.headers.get("authorization"))
        if token is not None:
            user = resolve_user_from_token(token, db)

    return {
        "request": request,
        "db": db,
        "user": user,
    }
