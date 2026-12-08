"""Integration tests for REST /auth/* endpoints, audit hygiene, and create_admin."""

import pytest
from sqlalchemy import select

from app.audit.events import UserEvents
from app.audit.service import write_event
from app.core.jwt import create_access_token, decode_token
from app.models.audit_event import AuditEvent


def test_register_validation_and_duplicate_checks(client):
    """Weak password -> 400, invalid email -> 422, duplicate email -> 409."""
    weak = client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": "password123456"},
    )
    assert weak.status_code == 400

    bad_email = client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "V4ult-Secur3-Passphrase!2026"},
    )
    assert bad_email.status_code == 422

    ok = client.post(
        "/auth/register",
        json={"email": "dup@example.com", "password": "V4ult-Secur3-Passphrase!2026"},
    )
    assert ok.status_code == 201

    dup = client.post(
        "/auth/register",
        json={"email": "DUP@example.com", "password": "V4ult-Secur3-Passphrase!2026"},
    )
    assert dup.status_code == 409


def test_register_login_and_me_flow(client, db_session):
    """Full flow: register -> login -> /auth/me -> audit events."""
    email = "alice@example.com"
    password = "V4ult-Secur3-Passphrase!2026"

    reg = client.post("/auth/register", json={"email": email, "password": password})
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["token_type"] == "bearer"
    claims = decode_token(reg_body["access_token"])
    assert claims["typ"] == "access"
    assert "jti" in claims and "exp" in claims and "iat" in claims

    login_ok = client.post("/auth/login", json={"email": email, "password": password})
    assert login_ok.status_code == 200
    token = login_ok.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    me_data = me.json()
    assert me_data["email"] == email
    assert me_data["is_admin"] is False
    assert "hashed_password" not in me_data

    events = list(db_session.scalars(select(AuditEvent).order_by(AuditEvent.id.asc())).all())
    event_types = [ev.event_type for ev in events]
    assert UserEvents.CREATED in event_types
    assert UserEvents.LOGIN_SUCCESS in event_types


def test_login_invalid_credentials_neutral_and_audited(client, db_session, regular_user):
    """Wrong password and unknown email must return identical 401 and audit without secrets."""
    bad_pw = client.post(
        "/auth/login",
        json={"email": regular_user.email, "password": "Wrong-Password-999!"},
    )
    unknown = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "Wrong-Password-999!"},
    )

    assert bad_pw.status_code == 401
    assert unknown.status_code == 401
    assert bad_pw.json()["detail"] == "Invalid credentials"
    assert unknown.json()["detail"] == "Invalid credentials"

    failures = list(
        db_session.scalars(
            select(AuditEvent).where(AuditEvent.event_type == UserEvents.LOGIN_FAILURE)
        ).all()
    )
    assert len(failures) == 2
    for ev in failures:
        assert "password" not in (ev.metadata_json or {})


def test_me_requires_valid_token(client):
    """GET /auth/me rejects missing, malformed, and expired tokens with 401."""
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401
    expired = create_access_token(sub="1", ttl_min=-1)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_audit_rejects_secret_metadata_keys(db_session):
    """write_event must refuse metadata containing sensitive secret keys."""
    for secret_key in ("password", "token", "secret", "pepper"):
        with pytest.raises(ValueError, match="secrets"):
            write_event(db_session, UserEvents.LOGIN_FAILURE, metadata={secret_key: "leak"})


def test_create_admin_script_creates_and_authenticates(client, test_session_factory, monkeypatch):
    """create_or_promote_admin creates an admin able to log in and call admin GraphQL."""
    import create_admin

    monkeypatch.setattr(create_admin, "SessionLocal", test_session_factory)
    admin = create_admin.create_or_promote_admin(
        "root@example.com",
        "R00t-Adm1n-Vault!Pass#2026",
    )
    assert admin.is_admin is True

    login = client.post(
        "/auth/login",
        json={"email": "root@example.com", "password": "R00t-Adm1n-Vault!Pass#2026"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    gql_res = client.post(
        "/graphql/",
        json={"query": "{ clients { id } }"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert gql_res.status_code == 200
    assert gql_res.json()["data"]["clients"] == []
