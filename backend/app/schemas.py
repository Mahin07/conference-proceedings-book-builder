from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128


class RegisterRequest(BaseModel):
    """Local-development tenant bootstrap payload."""

    university_name: str = Field(min_length=2, max_length=255)
    university_slug: str = Field(pattern=r"^[a-z0-9-]{2,100}$")
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class MeResponse(BaseModel):
    user_id: str
    email: EmailStr
    university_id: str
    role: str


class ConferenceResponse(BaseModel):
    """Read-only projection of a source-linked conference."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    source_system: str
    source_external_id: str
    title: str
    year: int


class AuditEventResponse(BaseModel):
    """Read-only projection of an audit event, exposed to university owners only."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    university_id: str
    action: str
    entity_type: str
    entity_id: str
    actor_user_id: str | None
    details: dict
    created_at: datetime
