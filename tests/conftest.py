import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.db.session import SessionLocal
from app.db.base import Base
from app.models.user import User
from app.core.auth import get_password_hash


@pytest.fixture(scope="function")
def client():
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="function")
def db_session():
    from app.db.session import engine
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture(scope="function")
def admin_user(db_session):
    user = User(
        username="admin",
        email="admin@test.com",
        hashed_password=get_password_hash("admin123"),
        full_name="Admin User",
        is_active=True,
        is_admin=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def regular_user(db_session):
    user = User(
        username="testuser",
        email="test@test.com",
        hashed_password=get_password_hash("test123"),
        full_name="Test User",
        is_active=True,
        is_admin=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture(scope="function")
def admin_token(client, admin_user):
    response = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "admin123"}
    )
    return response.json()["access_token"]


@pytest.fixture(scope="function")
def user_token(client, regular_user):
    response = client.post(
        "/api/auth/login",
        data={"username": "testuser", "password": "test123"}
    )
    return response.json()["access_token"]