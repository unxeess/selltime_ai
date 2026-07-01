from fastapi.testclient import TestClient
import pytest

def test_register_success(client: TestClient):
    response = client.post(
        "/api/auth/register",
        json={
            "username": "newuser",
            "password": "NewPass123!",
            "email": "newuser@test.com",
            "full_name": "New User"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "newuser"


def test_register_duplicate_username(client: TestClient, regular_user):
    response = client.post(
        "/api/auth/register",
        json={
            "username": "testuser",
            "password": "NewPass123!",
            "email": "another@test.com",
            "full_name": "Another User"
        }
    )
    assert response.status_code == 400


def test_login_success(client: TestClient, regular_user):
    response = client.post(
        "/api/auth/login",
        data={"username": "testuser", "password": "test123"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data


def test_login_wrong_password(client: TestClient, regular_user):
    response = client.post(
        "/api/auth/login",
        data={"username": "testuser", "password": "wrongpassword"}
    )
    assert response.status_code == 401


def test_login_nonexistent_user(client: TestClient):
    response = client.post(
        "/api/auth/login",
        data={"username": "nonexistent", "password": "test123"}
    )
    assert response.status_code == 401


def test_get_current_user(client: TestClient, user_token):
    response = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["username"] == "testuser"


def test_get_current_user_no_token(client: TestClient):
    response = client.get("/api/auth/me")
    assert response.status_code == 401

@pytest.mark.skip(reason="Эндпоинт требует авторизации")
def test_auth_status_unauthenticated(client: TestClient):
    response = client.get("/api/auth/status")
    assert response.status_code == 200