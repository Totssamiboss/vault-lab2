"""Integration tests for Ariadne GraphQL queries, mutations, and directives."""


def _gql(client, query: str, variables: dict | None = None, token: str | None = None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.post(
        "/graphql",
        json={"query": query, "variables": variables or {}},
        headers=headers,
    )


def test_me_query_requires_authentication(client, user_token, regular_user):
    """me query must fail without token and succeed for authenticated users."""
    unauth = _gql(client, "{ me { id email isAdmin } }")
    assert unauth.status_code == 200
    assert unauth.json()["errors"][0]["message"] == "Authentication required"

    auth = _gql(client, "{ me { id email isAdmin } }", token=user_token)
    assert auth.status_code == 200
    body = auth.json()
    assert "errors" not in body
    assert body["data"]["me"]["email"] == regular_user.email


def test_users_query_requires_admin(client, user_token, admin_token, regular_user):
    """users query must reject non-admin users with 'Admin only'."""
    forbidden = _gql(client, "{ users { id email } }", token=user_token)
    assert forbidden.status_code == 200
    assert forbidden.json()["errors"][0]["message"] == "Admin only"

    allowed = _gql(
        client,
        'query ($search: String) { users(search: $search) { id email isActive } }',
        variables={"search": "member"},
        token=admin_token,
    )
    assert allowed.status_code == 200
    data = allowed.json()["data"]
    assert len(data["users"]) == 1
    assert data["users"][0]["email"] == regular_user.email


def test_create_client_and_audit_events(client, admin_token):
    """Admin can create an OAuth client and inspect the audit trail."""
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
        '{ auditEvents(eventType: "client.created") { eventType actorId metadata } }',
        token=admin_token,
    )
    events = audit.json()["data"]["auditEvents"]
    assert len(events) == 1
    assert events[0]["eventType"] == "client.created"
    assert events[0]["metadata"]["name"] == "Dashboard App"


def test_disable_user_prevents_subsequent_access(client, admin_token, user_token, regular_user):
    """Disabling a user updates isActive, records audit, and blocks token usage."""
    disabled = _gql(
        client,
        "mutation ($userId: ID!) { disableUser(userId: $userId) { id isActive } }",
        variables={"userId": str(regular_user.id)},
        token=admin_token,
    )
    assert disabled.status_code == 200
    assert disabled.json()["data"]["disableUser"]["isActive"] is False

    me_after = client.get("/auth/me", headers={"Authorization": f"Bearer {user_token}"})
    assert me_after.status_code == 401


def test_register_user_mutation(client):
    """Public registerUser mutation creates a user and returns AuthPayload."""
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


def test_admin_static_and_graphql_playground_served(client):
    """Root health, /admin SPA, and /graphql Playground must respond with 200."""
    assert client.get("/").status_code == 200
    admin_res = client.get("/admin/")
    assert admin_res.status_code == 200
    assert "Vault" in admin_res.text

    gql_get = client.get("/graphql/")
    assert gql_get.status_code == 200

