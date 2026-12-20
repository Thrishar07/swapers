import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Force isolated test configuration before importing app
TEST_JWT_SECRET = "test-secret-key-for-swapers-phase1-unit-tests-only-32b"
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SUPABASE_JWT_SECRET"] = TEST_JWT_SECRET
os.environ["RATE_LIMIT_DEFAULT"] = "1000/minute"

from app.core.config import get_settings

get_settings.cache_clear()

import app.models  # noqa: F401
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.profile import Profile

USER_A_ID = UUID("11111111-1111-1111-1111-111111111111")
USER_B_ID = UUID("22222222-2222-2222-2222-222222222222")
SUSPENDED_ID = UUID("33333333-3333-3333-3333-333333333333")


def make_token(user_id: UUID, *, expired: bool = False, email: str = "user@example.com") -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(hours=1)
    return jwt.encode(
        {
            "sub": str(user_id),
            "aud": "authenticated",
            "email": email,
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
            "user_metadata": {"display_name": email.split("@")[0]},
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        session.add_all(
            [
                Profile(id=USER_A_ID, display_name="Aarav Sharma", city="Bengaluru"),
                Profile(id=USER_B_ID, display_name="Meera Nair", city="Bengaluru"),
                Profile(id=SUSPENDED_ID, display_name="Blocked User", city="Pune", is_suspended=True),
            ]
        )
        session.commit()
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def auth_headers(user_id: UUID, *, expired: bool = False) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(user_id, expired=expired)}"}
