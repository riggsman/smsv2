"""Simple test to verify FastAPI test client works."""

from fastapi.testclient import TestClient
from app.main import app


def test_health():
    """Test health endpoint."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
