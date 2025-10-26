"""Tests for shared state management."""

import threading
import time
from datetime import datetime

import pytest

from dj_bones.state import ApplicationState, PlaybackStatus, ServoStatus, get_state, reset_state


@pytest.fixture(autouse=True)
def reset_shared_state() -> None:
    """Reset shared state before each test."""
    reset_state()


def test_playback_status_creation() -> None:
    """Test PlaybackStatus dataclass creation."""
    status = PlaybackStatus(
        is_playing=True,
        track_name="Test Track",
        artist="Test Artist",
        album="Test Album",
        progress_ms=60000,
        duration_ms=180000,
    )

    assert status.is_playing is True
    assert status.track_name == "Test Track"
    assert status.artist == "Test Artist"
    assert status.album == "Test Album"
    assert status.progress_ms == 60000
    assert status.duration_ms == 180000


def test_servo_status_creation() -> None:
    """Test ServoStatus dataclass creation."""
    status = ServoStatus(channel=5, angle=90.0, is_active=True)

    assert status.channel == 5
    assert status.angle == 90.0
    assert status.is_active is True


def test_application_state_initialization() -> None:
    """Test ApplicationState initialization."""
    state = ApplicationState()

    assert state.spotify_connected is False
    assert state.servo_controller_ready is False
    assert isinstance(state.playback, PlaybackStatus)
    assert isinstance(state.servos, dict)
    assert isinstance(state.devices, list)
    assert state.error_message is None
    assert isinstance(state.started_at, datetime)


def test_update_playback() -> None:
    """Test updating playback status."""
    state = ApplicationState()

    state.update_playback(
        is_playing=True,
        track_name="New Track",
        artist="New Artist",
        album="New Album",
        progress_ms=30000,
        duration_ms=200000,
        device_name="My Speaker",
    )

    assert state.playback.is_playing is True
    assert state.playback.track_name == "New Track"
    assert state.playback.artist == "New Artist"
    assert state.playback.album == "New Album"
    assert state.playback.progress_ms == 30000
    assert state.playback.duration_ms == 200000
    assert state.playback.device_name == "My Speaker"
    assert state.playback.last_updated is not None


def test_update_servo() -> None:
    """Test updating servo status."""
    state = ApplicationState()

    state.update_servo(0, 45.0, is_active=True)
    state.update_servo(1, 90.0, is_active=False)

    assert 0 in state.servos
    assert 1 in state.servos
    assert state.servos[0].angle == 45.0
    assert state.servos[0].is_active is True
    assert state.servos[1].angle == 90.0
    assert state.servos[1].is_active is False
    assert state.servos[0].last_updated is not None


def test_update_devices() -> None:
    """Test updating device list."""
    state = ApplicationState()

    devices = [
        {"id": "device1", "name": "Device 1", "is_active": True},
        {"id": "device2", "name": "Device 2", "is_active": False},
    ]

    state.update_devices(devices)

    assert len(state.devices) == 2
    assert state.devices[0]["name"] == "Device 1"
    assert state.devices[1]["is_active"] is False


def test_set_connection_status() -> None:
    """Test setting connection status."""
    state = ApplicationState()

    state.set_spotify_connected(True)
    assert state.spotify_connected is True

    state.set_servo_controller_ready(True)
    assert state.servo_controller_ready is True


def test_set_error() -> None:
    """Test setting error message."""
    state = ApplicationState()

    state.set_error("Test error message")
    assert state.error_message == "Test error message"

    state.set_error(None)
    assert state.error_message is None


def test_get_snapshot() -> None:
    """Test getting state snapshot."""
    state = ApplicationState()

    state.set_spotify_connected(True)
    state.set_servo_controller_ready(True)
    state.update_playback(is_playing=True, track_name="Test Track")
    state.update_servo(0, 90.0)
    state.update_devices([{"id": "device1", "name": "Device 1"}])

    snapshot = state.get_snapshot()

    assert snapshot["spotify_connected"] is True
    assert snapshot["servo_controller_ready"] is True
    assert snapshot["playback"]["is_playing"] is True
    assert snapshot["playback"]["track_name"] == "Test Track"
    assert "0" in snapshot["servos"]
    assert snapshot["servos"]["0"]["angle"] == 90.0
    assert len(snapshot["devices"]) == 1
    assert "uptime_seconds" in snapshot


def test_get_state_singleton() -> None:
    """Test that get_state returns singleton instance."""
    state1 = get_state()
    state2 = get_state()

    assert state1 is state2

    # Changes to one should reflect in the other
    state1.set_spotify_connected(True)
    assert state2.spotify_connected is True


def test_reset_state() -> None:
    """Test resetting state."""
    state1 = get_state()
    state1.set_spotify_connected(True)

    reset_state()

    state2 = get_state()
    assert state2 is not state1
    assert state2.spotify_connected is False


def test_thread_safety() -> None:
    """Test thread-safe state updates."""
    state = get_state()
    results = []

    def update_playback_thread(track_number: int) -> None:
        """Thread function to update playback."""
        for i in range(100):
            state.update_playback(
                is_playing=True, track_name=f"Track {track_number}-{i}", progress_ms=i * 1000
            )
        results.append(True)

    def update_servo_thread(servo_id: int) -> None:
        """Thread function to update servo."""
        for angle in range(0, 180, 10):
            state.update_servo(servo_id, float(angle))
        results.append(True)

    # Create multiple threads
    threads = []
    for i in range(5):
        t1 = threading.Thread(target=update_playback_thread, args=(i,))
        t2 = threading.Thread(target=update_servo_thread, args=(i,))
        threads.extend([t1, t2])

    # Start all threads
    for thread in threads:
        thread.start()

    # Wait for completion
    for thread in threads:
        thread.join()

    # Verify all threads completed
    assert len(results) == 10

    # Verify final state is valid
    snapshot = state.get_snapshot()
    assert snapshot["playback"]["track_name"] is not None
    assert len(snapshot["servos"]) == 5


def test_concurrent_snapshot_access() -> None:
    """Test concurrent snapshot access doesn't cause issues."""
    state = get_state()
    state.update_playback(is_playing=True, track_name="Concurrent Test")

    snapshots = []

    def get_snapshot_thread() -> None:
        """Thread function to get snapshot."""
        for _ in range(50):
            snapshot = state.get_snapshot()
            snapshots.append(snapshot)

    threads = [threading.Thread(target=get_snapshot_thread) for _ in range(5)]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    # All snapshots should be valid
    assert len(snapshots) == 250
    for snapshot in snapshots:
        assert "playback" in snapshot
        assert snapshot["playback"]["track_name"] == "Concurrent Test"


def test_uptime_calculation() -> None:
    """Test uptime calculation in snapshot."""
    state = ApplicationState()

    # Wait a bit
    time.sleep(0.1)

    snapshot = state.get_snapshot()
    assert snapshot["uptime_seconds"] >= 0.1
    assert snapshot["uptime_seconds"] < 1.0  # Should be less than 1 second
