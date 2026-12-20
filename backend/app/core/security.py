import logging
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models.profile import Profile

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def _get_jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True)


def verify_supabase_token(token: str) -> dict[str, Any]:
    """
    Verify a Supabase Auth JWT.
    Supports both legacy HS256 (SUPABASE_JWT_SECRET) and newer asymmetric
    ES256/RS256 tokens (SUPABASE_JWKS_URL).
    """
    settings = get_settings()
    try:
        header = jwt.get_unverified_header(token)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Malformed authentication token."},
        ) from exc

    alg = header.get("alg", "HS256")
    try:
        if alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail={
                        "code": "AUTH_NOT_CONFIGURED",
                        "message": "SUPABASE_JWT_SECRET is not configured on the backend.",
                    },
                )
            return jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
            )

        jwks_url = settings.supabase_jwks_url or (
            f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
            if settings.supabase_url
            else ""
        )
        if not jwks_url:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={
                    "code": "AUTH_NOT_CONFIGURED",
                    "message": "SUPABASE_JWKS_URL or SUPABASE_URL is not configured.",
                },
            )
        signing_key = _get_jwks_client(jwks_url).get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=[alg],
            audience="authenticated",
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TOKEN_EXPIRED", "message": "Your session has expired. Please sign in again."},
        ) from exc
    except jwt.InvalidTokenError as exc:
        logger.warning("JWT verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Invalid authentication token."},
        ) from exc


def get_current_profile(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Profile:
    """Resolve and validate the authenticated user's Profile row."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "NOT_AUTHENTICATED", "message": "Authentication token required."},
        )

    payload = verify_supabase_token(credentials.credentials)
    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Token is missing subject claim."},
        )

    try:
        user_id = UUID(sub)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "INVALID_TOKEN", "message": "Token subject is not a valid UUID."},
        ) from exc

    profile = db.get(Profile, user_id)
    if profile is None:
        # Safety net: create profile if Supabase DB trigger wasn't executed yet
        metadata = payload.get("user_metadata") or {}
        email = payload.get("email") or ""
        fallback_name = (
            metadata.get("display_name")
            or (email.split("@")[0] if "@" in email else "Swaper")
        )[:80]
        profile = Profile(
            id=user_id,
            display_name=fallback_name if len(fallback_name) >= 2 else "Swaper",
            city=(metadata.get("city") or "")[:100],
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)

    if profile.is_suspended:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ACCOUNT_SUSPENDED", "message": "This account has been suspended."},
        )

    return profile


def get_optional_profile(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Profile | None:
    """Return the authenticated profile when a valid token is sent, otherwise None."""
    if not credentials or credentials.scheme.lower() != "bearer":
        return None
    try:
        return get_current_profile(credentials=credentials, db=db)
    except HTTPException:
        return None


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing RBAC (e.g. require_roles('admin', 'moderator'))."""

    def _checker(profile: Profile = Depends(get_current_profile)) -> Profile:
        if profile.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"code": "FORBIDDEN", "message": "You do not have permission for this action."},
            )
        return profile

    return _checker
