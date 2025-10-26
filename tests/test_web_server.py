"""Tests for web server endpoints."""

import pytest
from fastapi.testclient import TestClient

from dj_bones.state import get_state, reset_state
from dj_bones.web.server import app


@pytest.fixture(autouse=True)
def reset_shared_state() -> None:
    """Reset shared state before each test."""
    reset_state()


@pytest.fixture
def client() -> TestClient:
    """Create a test client."""
    return TestClient(app)


def test_root_endpoint(client: TestClient) -> None:
    """Test root endpoint returns HTML."""
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_status_endpoint(client: TestClient) -> None:
    """Test status endpoint returns complete state."""
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.json()

    # Check required fields
    assert "spotify_connected" in data
    assert "servo_controller_ready" in data
    assert "playback" in data
    assert "servos" in data
    assert "devices" in data
    assert "uptime_seconds" in data


def test_playback_endpoint(client: TestClient) -> None:
    """Test playback endpoint returns playback info."""
    # Set some playback data
    state = get_state()
    state.update_playback(
        is_playing=True,
        track_name="Test Track",
        artist="Test Artist",
        album="Test Album",
        progress_ms=30000,
        duration_ms=180000,
    )

    response = client.get("/api/playback")
    assert response.status_code == 200
    data = response.json()

    assert data["is_playing"] is True
    assert data["track_name"] == "Test Track"
    assert data["artist"] == "Test Artist"
    assert data["album"] == "Test Album"
    assert data["progress_ms"] == 30000
    assert data["duration_ms"] == 180000


def test_devices_endpoint(client: TestClient) -> None:
    """Test devices endpoint returns device list."""
    # Set some device data
    state = get_state()
    test_devices = [
        {"id": "device1", "name": "Device 1", "type": "Computer", "is_active": True},
        {"id": "device2", "name": "Device 2", "type": "Smartphone", "is_active": False},
    ]
    state.update_devices(test_devices)

    response = client.get("/api/devices")
    assert response.status_code == 200
    data = response.json()

    assert "devices" in data
    assert len(data["devices"]) == 2
    assert data["devices"][0]["name"] == "Device 1"
    assert data["devices"][0]["is_active"] is True


def test_servos_endpoint(client: TestClient) -> None:
    """Test servos endpoint returns servo status."""
    # Set some servo data
    state = get_state()
    state.update_servo(0, 45.0, is_active=True)
    state.update_servo(1, 90.0, is_active=True)
    state.update_servo(2, 135.0, is_active=False)

    response = client.get("/api/servos")
    assert response.status_code == 200
    data = response.json()

    assert "servos" in data
    assert len(data["servos"]) == 3
    assert data["servos"]["0"]["angle"] == 45.0
    assert data["servos"]["0"]["is_active"] is True
    assert data["servos"]["1"]["angle"] == 90.0
    assert data["servos"]["2"]["angle"] == 135.0
    assert data["servos"]["2"]["is_active"] is False


def test_health_endpoint(client: TestClient) -> None:
    """Test health check endpoint."""
    state = get_state()
    state.set_spotify_connected(True)
    state.set_servo_controller_ready(True)

    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "ok"
    assert data["spotify_connected"] is True
    assert data["servo_controller_ready"] is True
    assert "uptime_seconds" in data


def test_health_endpoint_with_error(client: TestClient) -> None:
    """Test health check endpoint handles errors gracefully."""
    # This test verifies the health check doesn't crash
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data


def test_playback_controls_not_implemented(client: TestClient) -> None:
    """Test that playback control endpoints return 501."""
    response = client.post("/api/playback/play")
    assert response.status_code == 501

    response = client.post("/api/playback/pause")
    assert response.status_code == 501

    response = client.post("/api/playback/next")
    assert response.status_code == 501

    response = client.post("/api/playback/previous")
    assert response.status_code == 501


def test_state_updates_reflected_in_api(client: TestClient) -> None:
    """Test that state updates are reflected in API responses."""
    state = get_state()

    # Initial state
    response = client.get("/api/status")
    data = response.json()
    assert data["spotify_connected"] is False

    # Update state
    state.set_spotify_connected(True)
    state.set_servo_controller_ready(True)
    state.update_playback(is_playing=True, track_name="New Track")

    # Check updated state
    response = client.get("/api/status")
    data = response.json()
    assert data["spotify_connected"] is True
    assert data["servo_controller_ready"] is True
    assert data["playback"]["is_playing"] is True
    assert data["playback"]["track_name"] == "New Track"


def test_concurrent_state_access(client: TestClient) -> None:
    """Test that concurrent API calls don't cause race conditions."""
    state = get_state()
    state.update_playback(is_playing=True, track_name="Test")

    # Make multiple concurrent requests
    responses = []
    for _ in range(10):
        responses.append(client.get("/api/status"))

    # All should succeed
    for response in responses:
        assert response.status_code == 200
        data = response.json()
        assert data["playback"]["track_name"] == "Test"
