from fastapi.testclient import TestClient


def test_login_page(client: TestClient):
    response = client.get("/login")
    assert response.status_code == 200
    assert "SellTime AI" in response.text


def test_register_page(client: TestClient):
    response = client.get("/register")
    assert response.status_code == 200
    assert "Регистрация" in response.text


def test_predict_page_with_auth(client: TestClient, user_token):
    cookies = {"access_token": user_token}
    response = client.get("/predict", cookies=cookies)
    assert response.status_code == 200


def test_profile_page_requires_auth(client: TestClient):
    response = client.get("/profile", follow_redirects=False)
    assert response.status_code in [303, 302, 401]


def test_profile_page_with_auth(client: TestClient, user_token):
    cookies = {"access_token": user_token}
    response = client.get("/profile", cookies=cookies)
    assert response.status_code == 200
    assert "Профиль" in response.text


def test_forgot_password_page(client: TestClient):
    response = client.get("/forgot-password")
    assert response.status_code == 200


def test_not_found_page(client: TestClient):
    response = client.get("/nonexistent-page")
    assert response.status_code == 404