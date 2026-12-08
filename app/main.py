"""FastAPI application entrypoint mounting REST auth, GraphQL, and Admin SPA."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.auth.router import router as auth_router
from app.config import settings
from app.graphql.schema import graphql_app

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title=settings.app_name)

app.include_router(auth_router)
app.mount("/graphql", graphql_app)
app.mount("/admin", StaticFiles(directory=str(STATIC_DIR), html=True), name="admin")


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    """Return service status and key endpoint paths."""
    return {
        "service": settings.app_name,
        "environment": settings.environment,
        "graphql": "/graphql",
        "admin": "/admin",
    }
