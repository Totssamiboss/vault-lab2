"""Tests for password hashing, strength policy, and configuration validation."""

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.core.passwords import WeakPasswordError, hash_password, validate_policy, verify_password


def test_weak_password_empty_or_non_string_rejected():
    """Empty and non-string passwords must raise WeakPasswordError."""
    for bad in ("", None, 123456789012):
        with pytest.raises(WeakPasswordError):
            validate_policy(bad)  # type: ignore[arg-type]
        with pytest.raises(WeakPasswordError):
            hash_password(bad)  # type: ignore[arg-type]


def test_weak_password_short_and_predictable_rejected():
    """Short, repeated, common, and email-derived passwords must be rejected."""
    with pytest.raises(WeakPasswordError, match="at least"):
        validate_policy("Ab1!short")

    for weak in ("password123456", "aaaaaaaaaaaaaaa"):
        with pytest.raises(WeakPasswordError):
            validate_policy(weak)

    with pytest.raises(WeakPasswordError):
        validate_policy("alice.smith@example.com", user_inputs=["alice.smith@example.com"])

    with pytest.raises(WeakPasswordError):
        validate_policy("alice.smith123", user_inputs=["alice.smith@example.com"])


def test_strong_password_accepted_and_salted_argon2id():
    """Strong passwords pass policy, produce salted Argon2id hashes, and verify cleanly."""
    strong = "Correct-H0rse-Battery-Staple!91"
    validate_policy(strong, user_inputs=["user@example.com"])

    h1 = hash_password(strong)
    h2 = hash_password(strong)
    assert h1.startswith("$argon2id$")
    assert h1 != h2  # unique random salt per hash
    assert verify_password(strong, h1) is True
    assert verify_password("Wrong-Password-123!", h1) is False
    assert verify_password("", h1) is False
    assert verify_password(strong, "") is False
    assert verify_password(strong, "invalid-hash-format") is False


def test_missing_or_short_settings_raises_validation_error(monkeypatch):
    """Settings must fail loudly when required secrets are missing or too short."""
    for key in ("DATABASE_URL", "JWT_SECRET", "PASSWORD_PEPPER"):
        monkeypatch.delenv(key, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)

    monkeypatch.setenv("DATABASE_URL", "sqlite:///./x.db")
    monkeypatch.setenv("JWT_SECRET", "too-short")
    monkeypatch.setenv("PASSWORD_PEPPER", "x" * 32)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
