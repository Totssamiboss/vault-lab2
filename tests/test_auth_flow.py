"""Integration tests for REST /auth/* endpoints and audit logging."""

from sqlalchemy import select

from app.models.audit_event import AuditEvent


def test_register_weak_password_fails(client):
    """Weak passwords must be rejected during registration."""
    response = client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": "password123456"},
    )
    assert response.status_code == 400


def test_register_login_and_me_flow(client, db_session):
    """Full flow: register -> duplicate check -> login -> /auth/me -> audit events."""
    email = "alice@example.com"
    password = "V4ult-Secur3-Passphrase!2026"

    reg = client.post("/auth/register", json={"email": email, "password": password})
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["token_type"] == "bearer"
    assert reg_body["access_token"]

    dup = client.post("/auth/register", json={"email": email, "password": password})
    assert dup.status_code == 409

    login_ok = client.post("/auth/login", json={"email": email, "password": password})
    assert login_ok.status_code == 200
    token = login_ok.json()["access_token"]

    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == email
    assert me.json()["is_admin"] is False

    events = list(db_session.scalars(select(AuditEvent).order_by(AuditEvent.id.asc())).all())
    event_types = [ev.event_type for ev in events]
    assert "user.created" in event_types
    assert "user.login.success" in event_types


def test_login_invalid_credentials_neutral_and_audited(client, db_session, regular_user):
    """Wrong password and unknown email must both return 401 with neutral detail."""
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
            select(AuditEvent).where(AuditEvent.event_type == "user.login.failure")
        ).all()
    )
    assert len(failures) == 2
    for ev in failures:
        assert "password" not in (ev.metadata_json or {})


def test_me_requires_token(client):
    """GET /auth/me without a Bearer token must return 401."""
    response = client.get("/auth/me")
    assert response.status_code == 401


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
        "/graphql",
        json={"query": "{ clients { id } }"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert gql_res.status_code == 200
    assert gql_res.json()["data"]["clients"] == []

