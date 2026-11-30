from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_liveness():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_system_info_is_explicit_about_inference():
    response = client.get("/api/v1/system/info")
    assert response.status_code == 200
    assert response.json()["ai_inference"] == "not_configured"
