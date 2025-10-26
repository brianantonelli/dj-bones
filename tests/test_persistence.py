"""Tests for settings persistence system."""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from dj_bones.config.persistence import PersistentSettings, SettingsPersistence


class TestPersistentSettings:
    """Tests for PersistentSettings dataclass."""

    def test_default_values(self) -> None:
        """Test that default values are set correctly."""
        settings = PersistentSettings()

        # Jaw sync defaults
        assert settings.jaw_sync_mode == "combo"
        assert settings.jaw_sync_enabled is True
        assert settings.jaw_closed_angle == 90.0
        assert settings.jaw_open_angle == 120.0
        assert settings.jaw_sensitivity == 1.0
        assert settings.jaw_latency_ms == 150

        # TTS defaults
        assert settings.tts_jaw_sync_enabled is True
        assert settings.tts_jaw_sync_sensitivity == 1.0
        assert settings.tts_audio_device_index is None

        # Metadata
        assert settings.version == "1.0"
        assert settings.last_updated is not None

    def test_validation_valid_settings(self) -> None:
        """Test validation with valid settings."""
        settings = PersistentSettings(
            jaw_closed_angle=90.0,
            jaw_open_angle=120.0,
            jaw_sync_mode="combo",
        )

        errors = settings.validate()
        assert len(errors) == 0

    def test_validation_invalid_jaw_mode(self) -> None:
        """Test validation catches invalid jaw sync mode."""
        settings = PersistentSettings(jaw_sync_mode="invalid")

        errors = settings.validate()
        assert len(errors) > 0
        assert any("jaw_sync_mode" in error for error in errors)

    def test_validation_invalid_angles(self) -> None:
        """Test validation catches invalid jaw angles."""
        # Test out of range
        settings = PersistentSettings(jaw_closed_angle=-10.0)
        errors = settings.validate()
        assert len(errors) > 0
        assert any("jaw_closed_angle" in error for error in errors)

        # Test equal angles
        settings = PersistentSettings(jaw_closed_angle=90.0, jaw_open_angle=90.0)
        errors = settings.validate()
        assert len(errors) > 0
        assert any("different" in error for error in errors)

    def test_validation_invalid_sensitivity(self) -> None:
        """Test validation catches invalid sensitivity values."""
        settings = PersistentSettings(jaw_sensitivity=10.0)
        errors = settings.validate()
        assert len(errors) > 0
        assert any("jaw_sensitivity" in error for error in errors)

    def test_validation_invalid_tts_settings(self) -> None:
        """Test validation catches invalid TTS settings."""
        # Invalid sensitivity
        settings = PersistentSettings(tts_jaw_sync_sensitivity=5.0)
        errors = settings.validate()
        assert len(errors) > 0
        assert any("tts_jaw_sync_sensitivity" in error for error in errors)

        # Invalid effects
        settings = PersistentSettings(tts_pitch_shift=20.0)
        errors = settings.validate()
        assert len(errors) > 0
        assert any("tts_pitch_shift" in error for error in errors)


class TestSettingsPersistence:
    """Tests for SettingsPersistence class."""

    @pytest.fixture
    def temp_config_dir(self) -> Path:
        """Create a temporary config directory for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    @pytest.fixture
    def persistence(self, temp_config_dir: Path) -> SettingsPersistence:
        """Create a SettingsPersistence instance with temp directory."""
        return SettingsPersistence(temp_config_dir)

    def test_initialization(self, persistence: SettingsPersistence) -> None:
        """Test that initialization creates config directory."""
        assert persistence.config_dir.exists()
        assert persistence.settings_file.parent.exists()

    def test_save_and_load(self, persistence: SettingsPersistence) -> None:
        """Test saving and loading settings."""
        # Create settings
        original = PersistentSettings(
            jaw_closed_angle=85.0,
            jaw_open_angle=125.0,
            jaw_sync_mode="beat",
            tts_jaw_sync_sensitivity=1.5,
        )

        # Save
        success = persistence.save(original)
        assert success is True
        assert persistence.settings_file.exists()

        # Load
        loaded = persistence.load()
        assert loaded is not None
        assert loaded.jaw_closed_angle == 85.0
        assert loaded.jaw_open_angle == 125.0
        assert loaded.jaw_sync_mode == "beat"
        assert loaded.tts_jaw_sync_sensitivity == 1.5

    def test_load_nonexistent_file(self, persistence: SettingsPersistence) -> None:
        """Test loading when file doesn't exist."""
        loaded = persistence.load()
        assert loaded is None

    def test_save_invalid_settings(self, persistence: SettingsPersistence) -> None:
        """Test that invalid settings are not saved."""
        invalid = PersistentSettings(jaw_sync_mode="invalid")

        success = persistence.save(invalid)
        assert success is False
        assert not persistence.settings_file.exists()

    def test_load_corrupt_json(
        self, persistence: SettingsPersistence, temp_config_dir: Path
    ) -> None:
        """Test loading corrupt JSON file."""
        # Write invalid JSON
        settings_file = temp_config_dir / "settings.json"
        settings_file.write_text("{ invalid json }")

        loaded = persistence.load()
        assert loaded is None

    def test_load_missing_fields(
        self, persistence: SettingsPersistence, temp_config_dir: Path
    ) -> None:
        """Test loading settings with missing fields uses defaults."""
        # Write minimal JSON
        settings_file = temp_config_dir / "settings.json"
        settings_file.write_text('{"version": "1.0", "jaw_closed_angle": 85.0}')

        loaded = persistence.load()
        assert loaded is not None
        assert loaded.jaw_closed_angle == 85.0
        assert loaded.jaw_open_angle == 120.0  # Default

    def test_atomic_write(self, persistence: SettingsPersistence) -> None:
        """Test that save uses atomic write (temp file + replace)."""
        settings = PersistentSettings()

        # Mock replace to verify atomic write
        with patch.object(Path, "replace") as mock_replace:
            persistence.save(settings)
            mock_replace.assert_called_once()

    def test_reset_to_defaults(self, persistence: SettingsPersistence) -> None:
        """Test resetting settings to defaults."""
        # Create and save settings
        settings = PersistentSettings(jaw_closed_angle=85.0)
        persistence.save(settings)
        assert persistence.settings_file.exists()

        # Reset
        success = persistence.reset_to_defaults()
        assert success is True
        assert not persistence.settings_file.exists()

    def test_reset_nonexistent_file(self, persistence: SettingsPersistence) -> None:
        """Test reset when no settings file exists."""
        success = persistence.reset_to_defaults()
        assert success is True  # Should succeed even if no file

    def test_create_backup(self, persistence: SettingsPersistence) -> None:
        """Test creating backup of settings."""
        # Save settings first
        settings = PersistentSettings(jaw_closed_angle=85.0)
        persistence.save(settings)

        # Create backup
        backup_path = persistence.create_backup()
        assert backup_path is not None
        assert backup_path.exists()
        assert "backup" in backup_path.name

        # Verify backup content matches original
        with open(backup_path, "r") as f:
            backup_data = json.load(f)
        assert backup_data["jaw_closed_angle"] == 85.0

    def test_backup_nonexistent_file(self, persistence: SettingsPersistence) -> None:
        """Test backup when no settings file exists."""
        backup_path = persistence.create_backup()
        assert backup_path is None

    def test_json_format(self, persistence: SettingsPersistence) -> None:
        """Test that saved JSON is properly formatted."""
        settings = PersistentSettings()
        persistence.save(settings)

        # Read raw file
        content = persistence.settings_file.read_text()

        # Check formatting
        assert content.endswith("\n")  # Has trailing newline
        data = json.loads(content)
        assert "version" in data
        assert "jaw_closed_angle" in data
        assert "last_updated" in data

    def test_timestamp_updated_on_save(self, persistence: SettingsPersistence) -> None:
        """Test that timestamp is updated when saving."""
        settings = PersistentSettings()
        original_timestamp = settings.last_updated

        # Save
        persistence.save(settings)

        # Load and check timestamp changed
        loaded = persistence.load()
        assert loaded is not None
        assert loaded.last_updated != original_timestamp

    def test_permission_error_handling(
        self, persistence: SettingsPersistence, temp_config_dir: Path
    ) -> None:
        """Test handling of permission errors during save."""
        settings = PersistentSettings()

        # Make directory read-only
        temp_config_dir.chmod(0o444)

        try:
            success = persistence.save(settings)
            assert success is False
        finally:
            # Restore permissions for cleanup
            temp_config_dir.chmod(0o755)

    def test_version_compatibility(
        self, persistence: SettingsPersistence, temp_config_dir: Path
    ) -> None:
        """Test loading settings with different version."""
        # Write settings with future version
        settings_file = temp_config_dir / "settings.json"
        data = {
            "version": "2.0",
            "jaw_closed_angle": 85.0,
            "jaw_open_angle": 125.0,
        }
        settings_file.write_text(json.dumps(data))

        # Should still load (with warning)
        loaded = persistence.load()
        assert loaded is not None
        assert loaded.jaw_closed_angle == 85.0


class TestSettingsIntegration:
    """Integration tests for settings persistence with Settings class."""

    @pytest.fixture
    def temp_config_dir(self) -> Path:
        """Create a temporary config directory for testing."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    def test_load_without_persistence(self) -> None:
        """Test loading settings without persistence enabled."""
        from dj_bones.config.settings import Settings

        with patch.dict("os.environ", {}, clear=True):
            settings = Settings.load(load_persisted=False)
            assert settings.persistence is None
            assert settings.persisted_settings is None

    def test_save_current_settings(self, temp_config_dir: Path) -> None:
        """Test saving current runtime settings."""
        from dj_bones.config.settings import Settings

        # Clear environment and mock both Path.home and load_dotenv
        with patch.dict("os.environ", {}, clear=True):
            with patch("dj_bones.config.settings.Path.home") as mock_home:
                with patch("dj_bones.config.settings.load_dotenv"):
                    mock_home.return_value = temp_config_dir.parent
                    settings = Settings.load(load_persisted=True)

                    # Modify some settings
                    settings.jaw.closed_angle = 85.0
                    settings.jaw.open_angle = 125.0

                    # Save
                    success = settings.save_current_settings()
                    assert success is True

            # Load fresh instance with same mocks
            with patch("dj_bones.config.settings.Path.home") as mock_home:
                with patch("dj_bones.config.settings.load_dotenv"):
                    mock_home.return_value = temp_config_dir.parent
                    settings2 = Settings.load(load_persisted=True)
                    assert settings2.jaw.closed_angle == 85.0
                    assert settings2.jaw.open_angle == 125.0

    def test_env_vars_override_persisted(self, temp_config_dir: Path) -> None:
        """Test that environment variables override persisted settings."""
        from dj_bones.config.settings import Settings

        # First, save some settings
        with patch.dict("os.environ", {}, clear=True):
            with patch("dj_bones.config.settings.Path.home") as mock_home:
                mock_home.return_value = temp_config_dir.parent
                settings = Settings.load(load_persisted=True)
                settings.jaw.closed_angle = 85.0
                settings.save_current_settings()

        # Now load with env var set
        with patch.dict("os.environ", {"JAW_CLOSED_ANGLE": "95.0"}):
            with patch("dj_bones.config.settings.Path.home") as mock_home:
                mock_home.return_value = temp_config_dir.parent
                settings = Settings.load(load_persisted=True)
                # Env var should win
                assert settings.jaw.closed_angle == 95.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
