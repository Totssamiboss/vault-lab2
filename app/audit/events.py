"""Canonical audit event type constants."""


class UserEvents:
    """Audit event names related to user lifecycle and authentication."""

    CREATED = "user.created"
    LOGIN_SUCCESS = "user.login.success"
    LOGIN_FAILURE = "user.login.failure"
    DISABLED = "user.disabled"


class ClientEvents:
    """Audit event names related to OAuth clients."""

    CREATED = "client.created"
