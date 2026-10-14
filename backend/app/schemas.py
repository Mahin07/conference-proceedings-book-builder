from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128


class RegisterRequest(BaseModel):
    """Local-development tenant bootstrap payload."""

    model_config = ConfigDict(extra="forbid")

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
    is_platform_admin: bool
    university_id: str | None = None
    role: str | None = None


class UniversityCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=255)
    slug: str = Field(pattern=r"^[a-z0-9-]{2,100}$")
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least two non-whitespace characters")
        return value


class UniversityUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=255)
    slug: str | None = Field(default=None, pattern=r"^[a-z0-9-]{2,100}$")
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least two non-whitespace characters")
        return value

    @model_validator(mode="after")
    def validate_changes(self) -> "UniversityUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one university field must be provided")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("University fields cannot be null")
        return self


class UniversityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    is_active: bool
    created_at: datetime


class ConferenceCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    university_id: str = Field(min_length=1, max_length=36)
    title: str = Field(min_length=1, max_length=500)
    year: int = Field(ge=1000, le=9999)
    source_system: str | None = Field(default=None, min_length=1, max_length=100)
    source_external_id: str | None = Field(default=None, min_length=1, max_length=255)
    is_active: bool = True

    @field_validator("title", "source_system", "source_external_id")
    @classmethod
    def strip_nonempty_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Field cannot contain only whitespace")
        return value

    @model_validator(mode="after")
    def validate_source_pair(self) -> "ConferenceCreateRequest":
        if (self.source_system is None) != (self.source_external_id is None):
            raise ValueError("Source system and external ID must be provided together")
        return self


class ConferenceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    university_id: str | None = Field(default=None, min_length=1, max_length=36)
    title: str | None = Field(default=None, min_length=1, max_length=500)
    year: int | None = Field(default=None, ge=1000, le=9999)
    source_system: str | None = Field(default=None, min_length=1, max_length=100)
    source_external_id: str | None = Field(default=None, min_length=1, max_length=255)
    is_active: bool | None = None

    @field_validator("title", "source_system", "source_external_id")
    @classmethod
    def strip_nonempty_text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Field cannot contain only whitespace")
        return value

    @model_validator(mode="after")
    def validate_changes(self) -> "ConferenceUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one conference field must be provided")
        if any(
            getattr(self, name) is None
            for name in self.model_fields_set & {"university_id", "title", "year", "is_active"}
        ):
            raise ValueError("Conference fields cannot be null")
        return self


class ConferenceResponse(BaseModel):
    """Read-only projection of a conference."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    university_id: str
    source_system: str | None
    source_external_id: str | None
    title: str
    year: int
    is_active: bool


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
