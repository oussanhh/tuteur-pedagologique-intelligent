"""Schémas Pydantic pour l'authentification."""
from typing import Optional
from pydantic import BaseModel, EmailStr, field_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    display_name: str
    role: str  # "student" | "teacher"
    level: Optional[str] = "college"
    grade: Optional[str] = None
    subject: Optional[str] = "Mathématiques"
    institution: Optional[str] = None

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Le mot de passe doit contenir au moins 8 caractères.")
        return v

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in ("student", "teacher"):
            raise ValueError("Le rôle doit être 'student' ou 'teacher'.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user_id: str
    role: str
    display_name: str


class UserResponse(BaseModel):
    id: str
    pseudonym: str
    email: str
    role: str
    display_name: str
    level: Optional[str] = None
    is_demo: bool = False

    model_config = {"from_attributes": True}
