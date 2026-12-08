"""Integration tests for Ariadne GraphQL queries, mutations, directives, and SPAs."""


def _gql(client, query: str, variables: dict | None = None, token: str | None = None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.post(
        "/graphql/",
        json={"query": query, "variables": variables or {}},
        headers=headers,
    )


def test_me_query_requires_authentication(client, user_token, regular_user):
    """me query must fail without token and succeed for authenticated users."""
    unauth = _gql(client, "{ me { id email isAdmin } }")
    assert unauth.status_code == 200
    assert unauth.json()["errors"][0]["message"] == "Authentication required"

    auth = _gql(client, "{ me { id email isActive isAdmin } }", token=user_token)
    assert auth.status_code == 200
    body = auth.json()
    assert "errors" not in body
    assert body["data"]["me"]["email"] == regular_user.email
    assert body["data"]["me"]["isActive"] is True
    assert body["data"]["me"]["isAdmin"] is False


def test_users_query_permissions_and_search(client, user_token, admin_token, regular_user):
    """users query enforces @isAuthenticated and @isAdmin and supports search/pagination."""
    unauth = _gql(client, "{ users { id } }")
    assert unauth.json()["errors"][0]["message"] == "Authentication required"

    forbidden = _gql(client, "{ users { id email } }", token=user_token)
    assert forbidden.json()["errors"][0]["message"] == "Admin only"

    allowed = _gql(
        client,
        "query ($search: String) { users(search: $search, limit: 10, offset: 0) { id email isActive } }",
        variables={"search": "member"},
        token=admin_token,
    )
    data = allowed.json()["data"]
    assert len(data["users"]) == 1
    assert data["users"][0]["email"] == regular_user.email


def test_create_client_validation_and_audit_events(client, user_token, admin_token):
    """Admin can create OAuth clients, non-admins cannot, and auditEvents records it."""
    forbidden = _gql(
        client,
        'mutation { createClient(name: "Denied") { id } }',
        token=user_token,
    )
    assert forbidden.json()["errors"][0]["message"] == "Admin only"

    empty_name = _gql(
        client,
        'mutation { createClient(name: "   ") { id } }',
        token=admin_token,
    )
    assert "empty" in empty_name.json()["errors"][0]["message"].lower()

    created = _gql(
        client,
        """
        mutation ($name: String!, $isConfidential: Boolean) {
          createClient(name: $name, isConfidential: $isConfidential) {
            id
            clientId
            name
            isConfidential
          }
        }
        """,
        variables={"name": "Dashboard App", "isConfidential": True},
        token=admin_token,
    )
    assert created.status_code == 200
    client_data = created.json()["data"]["createClient"]
    assert client_data["name"] == "Dashboard App"
    assert client_data["isConfidential"] is True
    assert client_data["clientId"]

    listed = _gql(client, "{ clients { name isConfidential } }", token=admin_token)
    assert listed.json()["data"]["clients"][0]["name"] == "Dashboard App"

    audit = _gql(
        client,
        '{ auditEvents(eventType: "client.created") { eventType actorId metadata createdAt } }',
        token=admin_token,
    )
    events = audit.json()["data"]["auditEvents"]
    assert len(events) == 1
    assert events[0]["eventType"] == "client.created"
    assert events[0]["metadata"]["name"] == "Dashboard App"
    assert events[0]["createdAt"].endswith("Z")


def test_disable_user_cases_and_access_revocation(client, admin_token, user_token, regular_user):
    """disableUser validates ID, revokes user access, and writes audit event."""
    missing = _gql(
        client,
        'mutation { disableUser(userId: "99999") { id } }',
        token=admin_token,
    )
    assert "not found" in missing.json()["errors"][0]["message"].lower()

    bad_id = _gql(
        client,
        'mutation { disableUser(userId: "abc") { id } }',
        token=admin_token,
    )
    assert "invalid" in bad_id.json()["errors"][0]["message"].lower()

    disabled = _gql(
        client,
        "mutation ($userId: ID!) { disableUser(userId: $userId) { id isActive } }",
        variables={"userId": str(regular_user.id)},
        token=admin_token,
    )
    assert disabled.status_code == 200
    assert disabled.json()["data"]["disableUser"]["isActive"] is False

    assert client.get("/auth/me", headers={"Authorization": f"Bearer {user_token}"}).status_code == 401


def test_register_user_mutation_cases(client):
    """Public registerUser validates email & password and returns AuthPayload."""
    bad_email = _gql(
        client,
        'mutation { registerUser(email: "bad", password: "Gql-Str0ng-Vault!Pass#88") { accessToken } }',
    )
    assert "errors" in bad_email.json()

    weak_pw = _gql(
        client,
        'mutation { registerUser(email: "weak@example.com", password: "123") { accessToken } }',
    )
    assert "errors" in weak_pw.json()

    res = _gql(
        client,
        """
        mutation ($email: String!, $password: String!) {
          registerUser(email: $email, password: $password) {
            accessToken
            tokenType
          }
        }
        """,
        variables={
            "email": "gqluser@example.com",
            "password": "Gql-Str0ng-Vault!Pass#88",
        },
    )
    assert res.status_code == 200
    payload = res.json()["data"]["registerUser"]
    assert payload["tokenType"] == "bearer"
    assert payload["accessToken"]


def test_static_pages_and_health_endpoints(client):
    """Root, /health, /admin/, /account/, and /graphql/ must respond 200."""
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["status"] == "ok"

    admin_res = client.get("/admin/")
    assert admin_res.status_code == 200
    assert "Vault" in admin_res.text

    account_res = client.get("/account/")
    assert account_res.status_code == 200
    assert "Регистрация" in account_res.text

    assert client.get("/graphql/").status_code == 200
