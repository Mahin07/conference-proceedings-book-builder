from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.config import get_settings
from app.dependencies import (
    DbSession,
    CurrentMembership,
    current_membership,
    current_user,
    resolve_current_membership,
    require_roles,
)
from app.models import AuditEvent, Conference, Membership, Role, University, User
from app.schemas import (
    AuditEventResponse,
    ConferenceResponse,
    LoginRequest,
    MeResponse,
    RegisterRequest,
    TokenResponse,
)
from app.security import create_access_token, hash_password, verify_password
from app.platform_admin import router as platform_admin_router

settings = get_settings()
app = FastAPI(title="ConferenceBookManager API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(platform_admin_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Liveness probe. Intentionally does not touch the database."""
    return {"status": "ok"}


@app.post(
    "/auth/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["auth"],
)
def register(payload: RegisterRequest, db: DbSession) -> TokenResponse:
    """Local-development bootstrap: creates one university and its owner account.

    This endpoint exists only so a developer can create the first tenant. It must be
    replaced by an invitation/SSO flow before any production deployment.
    """
    if settings.app_environment != "development" or not settings.public_registration_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled",
        )

    email = payload.email.lower()
    email_taken = db.scalar(select(User.id).where(User.email == email))
    slug_taken = db.scalar(select(University.id).where(University.slug == payload.university_slug))
    if email_taken is not None or slug_taken is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or university slug already exists",
        )

    university = University(name=payload.university_name, slug=payload.university_slug)
    user = User(email=email, password_hash=hash_password(payload.password))
    db.add_all([university, user])
    db.flush()

    db.add(Membership(university_id=university.id, user_id=user.id, role=Role.OWNER.value))
    db.add(
        AuditEvent(
            university_id=university.id,
            actor_user_id=user.id,
            action="university.bootstrap",
            entity_type="university",
            entity_id=university.id,
            details={"development_only": True},
        )
    )
    db.commit()
    return TokenResponse(access_token=create_access_token(user.id))


@app.post("/auth/login", response_model=TokenResponse, tags=["auth"])
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    has_membership = db.scalar(select(Membership.id).where(Membership.user_id == user.id))
    if has_membership is None and not user.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No university membership",
        )
    return TokenResponse(access_token=create_access_token(user.id))


@app.get("/auth/me", response_model=MeResponse, tags=["auth"])
def me(db: DbSession, user: User = Depends(current_user)) -> MeResponse:
    if user.is_platform_admin:
        return MeResponse(
            user_id=user.id,
            email=user.email,
            is_platform_admin=True,
        )
    membership = resolve_current_membership(user, db)
    return MeResponse(
        user_id=user.id,
        email=user.email,
        is_platform_admin=False,
        university_id=membership.university_id,
        role=membership.role,
    )


@app.get("/conferences", response_model=list[ConferenceResponse], tags=["conferences"])
def list_conferences(
    db: DbSession,
    current: CurrentMembership = Depends(current_membership),
) -> list[Conference]:
    """List conferences for the caller's university only.

    The tenant filter is applied server-side from the authenticated membership; it is
    never taken from a query parameter or request body.
    """
    statement = (
        select(Conference)
        .where(
            Conference.university_id == current.membership.university_id,
            Conference.is_active.is_(True),
        )
        .order_by(Conference.year.desc(), Conference.title)
    )
    return list(db.scalars(statement))


@app.get(
    "/conferences/{conference_id}",
    response_model=ConferenceResponse,
    tags=["conferences"],
)
def get_conference(
    conference_id: str,
    db: DbSession,
    current: CurrentMembership = Depends(current_membership),
) -> Conference:
    """Fetch one conference, scoped to the caller's university.

    A record owned by another tenant returns 404 (not 403) so the endpoint cannot be
    used to probe for the existence of other universities' identifiers.
    """
    statement = select(Conference).where(
        Conference.id == conference_id,
        Conference.university_id == current.membership.university_id,
        Conference.is_active.is_(True),
    )
    conference = db.scalar(statement)
    if conference is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conference not found")
    return conference


@app.get("/audit-events", response_model=list[AuditEventResponse], tags=["audit"])
def list_audit_events(
    db: DbSession,
    current: CurrentMembership = Depends(require_roles(Role.OWNER)),
) -> list[AuditEventResponse]:
    """Owners only. The role check runs in a server-side dependency, never in the UI."""
    statement = (
        select(AuditEvent)
        .where(AuditEvent.university_id == current.membership.university_id)
        .order_by(AuditEvent.created_at.desc())
        .limit(100)
    )
    return [AuditEventResponse.model_validate(event) for event in db.scalars(statement)]
