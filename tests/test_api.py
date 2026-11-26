from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200

def test_summary():
    response = client.get("/summary")
    assert response.status_code == 200
    assert isinstance(response.json(), dict)

def test_hotspots_limit():
    response = client.get("/hotspots?limit=10")
    assert response.status_code == 200
    assert len(response.json()) <= 10