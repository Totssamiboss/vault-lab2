"""Tests for password hashing, strength policy, and configuration validation."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.core.passwords import WeakPasswordError, hash_password, validate_policy, verify_password


def test_weak_password_short_rejected():
    """Passwords shorter than password_min_length must be rejected."""
    with pytest.raises(WeakPasswordError, match="at least"):
        validate_policy("Ab1!short")


def test_weak_password_common_or_matching_email_rejected():
    """Predictable passwords or passwords containing user email must fail zxcvbn check."""
    with pytest.raises(WeakPasswordError):
        validate_policy("password123456")

    with pytest.raises(WeakPasswordError):
        validate_policy("alice.smith@example.com", user_inputs=["alice.smith@example.com"])

    with pytest.raises(WeakPasswordError):
        validate_policy("alice.smith123", user_inputs=["alice.smith@example.com"])


def test_strong_password_accepted_and_verified():
    """Strong passwords pass policy, hash with Argon2id, and verify properly."""
    strong = "Correct-H0rse-Battery-Staple!91"
    validate_policy(strong, user_inputs=["user@example.com"])

    hashed = hash_password(strong)
    assert hashed.startswith("$argon2id$")
    assert verify_password(strong, hashed) is True
    assert verify_password("Wrong-Password-123!", hashed) is False


def test_missing_required_settings_raises_validation_error(monkeypatch):
    """Settings must fail loudly when required environment variables are missing."""
    for key in ("DATABASE_URL", "JWT_SECRET", "PASSWORD_PEPPER"):
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
