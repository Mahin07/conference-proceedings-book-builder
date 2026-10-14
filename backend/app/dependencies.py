from collections.abc import Callable
from typing import Annotated
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.config import get_settings
from app.database import get_db
from app.models import Membership, Role, User

bearer = HTTPBearer(auto_error=False)
DbSession = Annotated[Session, Depends(get_db)]


class CurrentMembership:
    def __init__(self, user: User, membership: Membership):
        self.user = user
        self.membership = membership


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: DbSession,
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = jwt.decode(credentials.credentials, get_settings().jwt_secret, algorithms=[get_settings().jwt_algorithm])
        user_id = payload.get("sub")
    except jwt.PyJWTError:
        user_id = None
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Active user required")
    return user


def current_membership(
    user: Annotated[User, Depends(current_user)], db: DbSession
) -> CurrentMembership:
    return CurrentMembership(user, resolve_current_membership(user, db))


def resolve_current_membership(user: User, db: Session) -> Membership:
    memberships = list(db.scalars(
        select(Membership)
        .where(Membership.user_id == user.id)
        .limit(2)
    ))
    if not memberships:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Active membership required")
    if len(memberships) > 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A single university membership is required",
        )
    membership = memberships[0]
    if not membership.university.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active university membership required",
        )
    return membership


def require_roles(*roles: Role) -> Callable:
    allowed = {role.value for role in roles}
    def dependency(current: Annotated[CurrentMembership, Depends(current_membership)]) -> CurrentMembership:
        if current.membership.role not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return current
    return dependency


def require_platform_admin() -> Callable:
    def dependency(current: Annotated[User, Depends(current_user)]) -> User:
        if not current.is_platform_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Platform administrator required",
            )
        return current

    return dependency
