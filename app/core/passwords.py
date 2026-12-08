"""Password hashing (Argon2id + pepper) and strength validation (zxcvbn)."""

from collections.abc import Sequence

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from zxcvbn import zxcvbn

from app.config import settings


class WeakPasswordError(ValueError):
    """Raised when a password fails length or zxcvbn strength policy."""


# OWASP-aligned Argon2id configuration (64 MiB memory, 3 iterations, 1 lane).
_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def _with_pepper(password: str) -> str:
    return f"{password}{settings.password_pepper}"


def validate_policy(password: str, user_inputs: Sequence[str] | None = None) -> None:
    """Validate password type, minimum length, and zxcvbn score (>= 3)."""
    if not isinstance(password, str) or not password:
        raise WeakPasswordError("Password must be a non-empty string.")

    if len(password) < settings.password_min_length:
        raise WeakPasswordError(
            f"Password must be at least {settings.password_min_length} characters long."
        )

    inputs: list[str] = []
    for item in user_inputs or []:
        if not item:
            continue
        inputs.append(item)
        if "@" in item:
            local_part = item.split("@", 1)[0]
            inputs.append(local_part)
            inputs.extend(part for part in local_part.replace("_", ".").split(".") if len(part) >= 3)

    evaluation = zxcvbn(password, user_inputs=inputs)
    score = evaluation.get("score", 0)
    if score < 3:
        feedback = evaluation.get("feedback", {})
        warning = feedback.get("warning") or "Password is too easy to guess."
        suggestions = feedback.get("suggestions") or []
        hint = f" {suggestions[0]}" if suggestions else ""
        raise WeakPasswordError(f"Weak password (score {score}/4): {warning}{hint}")


def hash_password(password: str) -> str:
    """Hash password combined with global pepper using Argon2id."""
    if not isinstance(password, str) or not password:
        raise WeakPasswordError("Password must be a non-empty string.")
    return _hasher.hash(_with_pepper(password))


def verify_password(password: str, hashed: str) -> bool:
    """Verify plaintext password + pepper against an Argon2id hash."""
    if not isinstance(password, str) or not password or not isinstance(hashed, str) or not hashed:
        return False
    try:
        return _hasher.verify(hashed, _with_pepper(password))
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
