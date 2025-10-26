"""Tests for configuration module."""

import os
from pathlib import Path

import pytest

from dj_bones.config.settings import ServoConfig, Settings, SpotifyConfig


class TestServoConfig:
    """Tests for ServoConfig dataclass."""

    def test_default_values(self) -> None:
        """Test default servo configuration values."""
        config = ServoConfig()
        assert config.i2c_address == 0x40
        assert config.frequency == 50
        assert config.min_pulse == 150
        assert config.max_pulse == 600
        assert config.num_channels == 16


class TestSpotifyConfig:
    """Tests for SpotifyConfig dataclass."""

    def test_default_values(self) -> None:
        """Test default Spotify configuration values."""
        config = SpotifyConfig()
        assert config.client_id == ""
        assert config.client_secret == ""
        assert config.redirect_uri == "http://localhost:8888/callback"
        assert "user-read-playback-state" in config.scope


class TestSettings:
    """Tests for Settings class."""

    def test_load_from_environment(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test loading settings from environment variables."""
        monkeypatch.setenv("SPOTIFY_CLIENT_ID", "test_client_id")
        monkeypatch.setenv("SPOTIFY_CLIENT_SECRET", "test_secret")
        monkeypatch.setenv("SERVO_I2C_ADDRESS", "0x41")

        settings = Settings.load()

        assert settings.spotify.client_id == "test_client_id"
        assert settings.spotify.client_secret == "test_secret"
        assert settings.servo.i2c_address == 0x41

    def test_default_directories_created(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Test that default directories are created."""
        test_home = tmp_path / "home"
        test_home.mkdir()
        monkeypatch.setenv("HOME", str(test_home))

        settings = Settings.load()

        assert settings.config_dir.exists()
        assert settings.cache_dir.exists()

    def test_validate_missing_credentials(self) -> None:
        """Test validation fails with missing credentials."""
        settings = Settings()
        errors = settings.validate()

        assert len(errors) == 2
        assert any("client ID" in error for error in errors)
        assert any("client secret" in error for error in errors)

    def test_validate_invalid_frequency(self) -> None:
        """Test validation fails with invalid servo frequency."""
        settings = Settings()
        settings.servo.frequency = 2000  # Out of valid range
        settings.spotify.client_id = "test"
        settings.spotify.client_secret = "test"

        errors = settings.validate()

        assert len(errors) == 1
        assert "frequency" in errors[0].lower()

    def test_validate_success(self) -> None:
        """Test validation passes with valid configuration."""
        settings = Settings()
        settings.spotify.client_id = "test_id"
        settings.spotify.client_secret = "test_secret"

        errors = settings.validate()

        assert len(errors) == 0
