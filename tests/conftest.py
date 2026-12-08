"""Shared pytest fixtures with an isolated SQLite database per test."""

import os

# Provide deterministic test defaults before importing app modules.
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_bootstrap.db")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-key-for-pytest-only-123456")
os.environ.setdefault("PASSWORD_PEPPER", "test-pepper-key-for-pytest-only-123456")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

import app.graphql.context as graphql_context
from app.core.jwt import create_access_token
from app.core.passwords import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import AuditEvent, OAuthClient, User  # noqa: F401


@pytest.fixture()
def test_session_factory(tmp_path):
    """Create a fresh SQLite database file for each test function."""
    db_file = tmp_path / "test_vault.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)
    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(test_session_factory) -> Session:
    """Provide a direct SQLAlchemy session connected to the isolated test DB."""
    session = test_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(test_session_factory, monkeypatch):
    """Provide FastAPI TestClient wired to the isolated test DB for both REST and GraphQL."""

    def override_get_db():
        db = test_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(graphql_context, "SessionLocal", test_session_factory)

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture()
def admin_user(db_session: Session) -> User:
    """Create and persist an active administrator user."""
    user = User(
        email="admin@example.com",
        hashed_password=hash_password("Adm1n-Sup3r-Str0ng!Pass#99"),
        is_active=True,
        is_admin=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def regular_user(db_session: Session) -> User:
    """Create and persist an active non-admin user."""
    user = User(
        email="member@example.com",
        hashed_password=hash_password("Memb3r-Str0ng-Vault!Pass#42"),
        is_active=True,
        is_admin=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture()
def admin_token(admin_user: User) -> str:
    """Return a valid JWT access token for the admin user."""
    return create_access_token(sub=str(admin_user.id))


@pytest.fixture()
def user_token(regular_user: User) -> str:
    """Return a valid JWT access token for the regular user."""
    return create_access_token(sub=str(regular_user.id))
