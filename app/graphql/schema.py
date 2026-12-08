"""Executable GraphQL schema assembly and ASGI application."""

from pathlib import Path

from ariadne import load_schema_from_path, make_executable_schema, snake_case_fallback_resolvers
from ariadne.asgi import GraphQL

from app.config import settings
from app.graphql.context import get_context_value
from app.graphql.directives import IsAdminDirective, IsAuthenticatedDirective
from app.graphql.resolvers import audit_event_type, client_type, json_scalar, mutation, query, user_type

SCHEMA_PATH = Path(__file__).with_name("schema.graphql")

type_defs = load_schema_from_path(str(SCHEMA_PATH))

schema = make_executable_schema(
    type_defs,
    query,
    mutation,
    user_type,
    client_type,
    audit_event_type,
    json_scalar,
    snake_case_fallback_resolvers,
    directives={
        "isAuthenticated": IsAuthenticatedDirective,
        "isAdmin": IsAdminDirective,
    },
)


class SessionClosingGraphQL:
    """ASGI wrapper ensuring the per-request SQLAlchemy session is always closed."""

    def __init__(self, asgi_app: GraphQL) -> None:
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send) -> None:
        try:
            await self.asgi_app(scope, receive, send)
        finally:
            db = scope.get("state", {}).get("db")
            if db is not None:
                db.close()


graphql_app = SessionClosingGraphQL(
    GraphQL(
        schema,
        context_value=get_context_value,
        debug=settings.environment == "development",
    )
)
