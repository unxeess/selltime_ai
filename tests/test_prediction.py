from fastapi.testclient import TestClient


def test_prediction_status(client: TestClient, user_token):
    response = client.get(
        "/api/prediction/status",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200


def test_predict_single(client: TestClient, user_token):
    payload = {
        "title": "iPhone 13 128GB",
        "description": "Отличное состояние, полный комплект",
        "price": 52000,
        "category_name": "Телефоны",
        "parent_category_name": "Личные вещи",
        "region": "Москва",
        "city": "Москва",
        "user_type": "Частное лицо"
    }
    response = client.post(
        "/api/prediction/predict",
        json=payload,
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert "predicted_days" in data


def test_predict_without_auth(client: TestClient):
    payload = {
        "title": "iPhone 13 128GB",
        "price": 52000,
        "category_name": "Телефоны"
    }
    response = client.post("/api/prediction/predict", json=payload)
    assert response.status_code == 401


def test_prediction_history(client: TestClient, user_token):
    response = client.get(
        "/api/prediction/history?limit=10",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200


def test_prediction_dashboard(client: TestClient, user_token):
    response = client.get(
        "/api/prediction/dashboard",
        headers={"Authorization": f"Bearer {user_token}"}
    )
    assert response.status_code == 200