"""Pydantic schemas for /auth/* REST endpoints."""

from pydantic import BaseModel, ConfigDict, EmailStr


class Credentials(BaseModel):
    """Email and password payload for registration and login."""

    email: EmailStr
    password: str

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "admin@example.com",
                "password": "Vault-Admin-Str0ng!2026",
            }
        }
    )


class TokenResponse(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"


class UserMeResponse(BaseModel):
    """Current authenticated user summary."""

    id: int
    email: EmailStr
    is_admin: bool
