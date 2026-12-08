"""CLI utility to create an administrator user or promote an existing user."""

import argparse
import getpass
import sys

from sqlalchemy import select

from app.audit.events import UserEvents
from app.audit.service import write_event
from app.auth.service import normalize_email
from app.core.passwords import WeakPasswordError, hash_password, validate_policy
from app.db.session import SessionLocal
from app.models.user import User


def create_or_promote_admin(email: str, password: str | None = None) -> User:
    """Create a new admin user or promote an existing account to admin."""
    normalized = normalize_email(email)
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == normalized))
        if user is not None:
            user.is_admin = True
            user.is_active = True
            if password:
                validate_policy(password, user_inputs=[normalized])
                user.hashed_password = hash_password(password)
            db.commit()
            db.refresh(user)
            return user

        if not password:
            raise ValueError("Password is required when creating a new administrator.")

        validate_policy(password, user_inputs=[normalized])
        user = User(
            email=normalized,
            hashed_password=hash_password(password),
            is_active=True,
            is_admin=True,
        )
        db.add(user)
        db.flush()

        write_event(
            db,
            UserEvents.CREATED,
            actor_id=user.id,
            metadata={"email": user.email, "is_admin": True},
            commit=True,
        )
        db.refresh(user)
        return user
    finally:
        db.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or promote a Vault admin user.")
    parser.add_argument("--email", help="Admin email address")
    parser.add_argument("--password", help="Admin password (prompted if omitted)")
    args = parser.parse_args()

    email = args.email or input("Admin email: ").strip()
    if not email:
        print("Error: email is required.", file=sys.stderr)
        return 1

    password = args.password
    if password is None:
        password = getpass.getpass("Admin password (leave empty only to promote existing user): ")
        password = password or None

    try:
        user = create_or_promote_admin(email=email, password=password)
    except (WeakPasswordError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Admin ready: id={user.id}, email={user.email}, is_admin={user.is_admin}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
