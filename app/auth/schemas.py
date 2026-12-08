"""Pydantic schemas for /auth/* REST endpoints."""

from pydantic import BaseModel, EmailStr


class Credentials(BaseModel):
    """Email and password payload for registration and login."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"


class UserMeResponse(BaseModel):
    """Current authenticated user summary."""

    id: int
    email: EmailStr
    is_admin: bool
