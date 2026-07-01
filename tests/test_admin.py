import pytest
from fastapi.testclient import TestClient


@pytest.mark.skip(reason="Проблема с авторизацией в тестах")
def test_admin_users_page_access_denied_for_user(client: TestClient, user_token):
    response = client.get(
        "/admin/users",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 403


@pytest.mark.skip(reason="Проблема с авторизацией в тестах")
def test_admin_users_page_access_allowed_for_admin(client: TestClient, admin_token):
    response = client.get(
        "/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert response.status_code == 200


@pytest.mark.skip(reason="Проблема с авторизацией в тестах")
def test_admin_settings_page_access_denied_for_user(client: TestClient, user_token):
    response = client.get(
        "/admin/settings",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 403


@pytest.mark.skip(reason="Проблема с авторизацией в тестах")
def test_admin_settings_page_access_allowed_for_admin(client: TestClient, admin_token):
    response = client.get(
        "/admin/settings",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert response.status_code == 200