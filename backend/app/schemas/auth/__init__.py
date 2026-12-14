"""Auth schemas __init__."""

from app.schemas.auth.request import (
    RegisterRequest,
    LoginRequest,
    RefreshTokenRequest,
    PasswordResetRequest,
    PasswordResetConfirmRequest,
    UpdateLanguageRequest,
)
from app.schemas.auth.response import (
    TokenResponse,
    UserResponse,
    MeResponse,
    MessageResponse,
)

__all__ = [
    "RegisterRequest",
    "LoginRequest",
    "RefreshTokenRequest",
    "PasswordResetRequest",
    "PasswordResetConfirmRequest",
    "UpdateLanguageRequest",
    "TokenResponse",
    "UserResponse",
    "MeResponse",
    "MessageResponse",
]
