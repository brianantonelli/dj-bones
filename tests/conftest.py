"""Pytest configuration and shared fixtures."""

from pathlib import Path

import pytest

from dj_bones.config.settings import Settings, ServoConfig, SpotifyConfig


@pytest.fixture
def mock_settings() -> Settings:
    """
    Provide a mock Settings instance for testing.

    Returns:
        Settings instance with test configuration
    """
    spotify = SpotifyConfig(
        client_id="test_client_id",
        client_secret="test_client_secret",
        redirect_uri="http://localhost:8888/callback",
    )

    servo = ServoConfig()

    return Settings(
        spotify=spotify,
        servo=servo,
        config_dir=Path("/tmp/dj-bones-test/config"),
        cache_dir=Path("/tmp/dj-bones-test/cache"),
    )


@pytest.fixture
def mock_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Set up mock environment variables for testing.

    Args:
        monkeypatch: Pytest monkeypatch fixture
    """
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "test_client_id")
    monkeypatch.setenv("SPOTIFY_CLIENT_SECRET", "test_client_secret")
    monkeypatch.setenv("SPOTIFY_REDIRECT_URI", "http://localhost:8888/callback")
    monkeypatch.setenv("SERVO_I2C_ADDRESS", "0x40")
    monkeypatch.setenv("SERVO_FREQUENCY", "50")
