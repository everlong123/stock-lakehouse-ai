"""Health endpoint tests."""

# Gọi điểm truy cập gốc và health để xác nhận cách API báo đang hoạt động.
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


# Bài kiểm thử yêu cầu payload['data']['status'] bằng 'ok'.
def test_health_ok() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["success"] is True
    assert payload["data"]["status"] == "ok"


# Bài kiểm thử yêu cầu response.json()['success'] trỏ đến đúng đối tượng True.
def test_root() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["success"] is True
