"""Tests for FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from src.app import app


@pytest.fixture
def client() -> TestClient:
    """Create a test client."""
    return TestClient(app)


class TestHealthCheck:
    """Tests for the health endpoint."""

    def test_health_returns_200(self, client: TestClient) -> None:
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"


class TestNewSession:
    """Tests for session management."""

    def test_create_session(self, client: TestClient) -> None:
        response = client.post("/api/session/new")
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data
        assert data["message_count"] == 0


class TestUpload:
    """Tests for file upload."""

    def test_unsupported_format(self, client: TestClient) -> None:
        response = client.post(
            "/api/upload",
            files={"file": ("test.xlsx", b"data", "application/octet-stream")},
            data={"session_id": "test-session"},
        )
        assert response.status_code == 400

    def test_empty_filename(self, client: TestClient) -> None:
        response = client.post(
            "/api/upload",
            files={"file": ("", b"", "application/octet-stream")},
            data={"session_id": "test-session"},
        )
        assert response.status_code in (400, 422)


class TestFrontend:
    """Tests for frontend serving."""

    def test_serves_html(self, client: TestClient) -> None:
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
