"""Sign-out endpoints that actually end a session on the server.

* ``POST /auth/logout`` revokes the token that made the request (this device only).
* ``POST /auth/logout-all`` raises the user's ``token_version``, which invalidates every token
  issued to that user before now (all devices).

Revoked token ids are kept only until the token would have expired anyway, then purged.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import delete

from app.dependencies import DbSession, bearer, current_user
from app.models import RevokedToken, User
from app.security import decode_access_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
def logout(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> Response:
    # current_user already verified the token, so decoding cannot fail here.
    claims = decode_access_token(credentials.credentials) if credentials else {}
    jti = claims.get("jti")
    now = datetime.now(UTC)
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < now))
    if jti and db.get(RevokedToken, jti) is None:
        expires_at = datetime.fromtimestamp(int(claims["exp"]), UTC) if claims.get("exp") else now
        db.add(RevokedToken(jti=jti, user_id=user.id, expires_at=expires_at))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/logout-all",
    status_code=status.HTTP_204_NO_CONTENT,
    response_model=None,
)
def logout_everywhere(user: Annotated[User, Depends(current_user)], db: DbSession) -> Response:
    user.token_version += 1
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
