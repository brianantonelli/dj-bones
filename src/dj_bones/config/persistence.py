"""Settings persistence for DJ Bones application."""

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class PersistentSettings:
    """
    Settings that are persisted to disk.

    These settings represent user preferences that should be restored
    on application startup. Environment variables take precedence over
    persisted settings.
    """

    # Jaw sync settings (music reactive)
    jaw_sync_mode: str = "combo"
    jaw_sync_enabled: bool = True
    jaw_closed_angle: float = 90.0
    jaw_open_angle: float = 120.0
    jaw_sensitivity: float = 1.0
    jaw_latency_ms: int = 150

    # TTS settings
    tts_jaw_sync_enabled: bool = True
    tts_jaw_sync_sensitivity: float = 1.0
    tts_jaw_sync_smoothing: float = 0.3
    tts_jaw_sync_threshold: float = 0.02
    tts_audio_device_index: int | None = None
    tts_audio_device_name: str | None = None

    # TTS audio effects
    tts_effects_enabled: bool = True
    tts_effect_preset: str = "demon"
    tts_pitch_shift: float = -10.0
    tts_speed_factor: float = 0.8
    tts_reverb_amount: float = 0.4
    tts_distortion: float = 0.0

    # Metadata
    version: str = "1.0"
    last_updated: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def validate(self) -> list[str]:
        """
        Validate persisted settings values.

        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []

        # Validate jaw sync mode
        if self.jaw_sync_mode not in ["beat", "loudness", "combo"]:
            errors.append(
                f"jaw_sync_mode must be 'beat', 'loudness', or 'combo', got '{self.jaw_sync_mode}'"
            )

        # Validate jaw angles
        if not 0 <= self.jaw_closed_angle <= 180:
            errors.append(f"jaw_closed_angle must be 0-180, got {self.jaw_closed_angle}")
        if not 0 <= self.jaw_open_angle <= 180:
            errors.append(f"jaw_open_angle must be 0-180, got {self.jaw_open_angle}")
        if self.jaw_closed_angle == self.jaw_open_angle:
            errors.append("jaw_open_angle must be different from jaw_closed_angle")

        # Validate sensitivity ranges
        if not 0.1 <= self.jaw_sensitivity <= 5.0:
            errors.append(f"jaw_sensitivity must be 0.1-5.0, got {self.jaw_sensitivity}")

        # Validate TTS settings
        if not 0.5 <= self.tts_jaw_sync_sensitivity <= 2.0:
            errors.append(
                f"tts_jaw_sync_sensitivity must be 0.5-2.0, got {self.tts_jaw_sync_sensitivity}"
            )
        if not 0.0 <= self.tts_jaw_sync_smoothing <= 1.0:
            errors.append(
                f"tts_jaw_sync_smoothing must be 0.0-1.0, got {self.tts_jaw_sync_smoothing}"
            )
        if not 0.0 <= self.tts_jaw_sync_threshold <= 1.0:
            errors.append(
                f"tts_jaw_sync_threshold must be 0.0-1.0, got {self.tts_jaw_sync_threshold}"
            )

        # Validate TTS effects
        if not -12.0 <= self.tts_pitch_shift <= 12.0:
            errors.append(f"tts_pitch_shift must be -12.0 to 12.0, got {self.tts_pitch_shift}")
        if not 0.5 <= self.tts_speed_factor <= 1.5:
            errors.append(f"tts_speed_factor must be 0.5-1.5, got {self.tts_speed_factor}")
        if not 0.0 <= self.tts_reverb_amount <= 1.0:
            errors.append(f"tts_reverb_amount must be 0.0-1.0, got {self.tts_reverb_amount}")
        if not 0.0 <= self.tts_distortion <= 1.0:
            errors.append(f"tts_distortion must be 0.0-1.0, got {self.tts_distortion}")

        # Validate latency
        if not -500 <= self.jaw_latency_ms <= 1000:
            errors.append(f"jaw_latency_ms must be -500 to 1000, got {self.jaw_latency_ms}")

        return errors


class SettingsPersistence:
    """
    Manages loading and saving persistent settings to disk.

    Settings are stored as JSON in ~/.config/dj-bones/settings.json.
    Environment variables always take precedence over persisted settings.
    """

    def __init__(self, config_dir: Path) -> None:
        """
        Initialize settings persistence.

        Args:
            config_dir: Configuration directory path (typically ~/.config/dj-bones)
        """
        self.config_dir = config_dir
        self.settings_file = config_dir / "settings.json"
        self.logger = logging.getLogger(__name__)

        # Ensure config directory exists
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def load(self) -> PersistentSettings | None:
        """
        Load persisted settings from disk.

        Returns:
            PersistentSettings instance if file exists and is valid, None otherwise
        """
        if not self.settings_file.exists():
            self.logger.info("No persisted settings file found (first run)")
            return None

        try:
            with open(self.settings_file, encoding="utf-8") as f:
                data = json.load(f)

            self.logger.info(f"Loaded settings from {self.settings_file}")

            # Handle version migrations if needed
            version = data.get("version", "1.0")
            if version != "1.0":
                self.logger.warning(
                    f"Unknown settings version: {version}, attempting to load anyway"
                )

            # Extract settings with defaults for missing fields
            settings = PersistentSettings(
                # Jaw sync settings
                jaw_sync_mode=data.get("jaw_sync_mode", "combo"),
                jaw_sync_enabled=data.get("jaw_sync_enabled", True),
                jaw_closed_angle=float(data.get("jaw_closed_angle", 90.0)),
                jaw_open_angle=float(data.get("jaw_open_angle", 120.0)),
                jaw_sensitivity=float(data.get("jaw_sensitivity", 1.0)),
                jaw_latency_ms=int(data.get("jaw_latency_ms", 150)),
                # TTS settings
                tts_jaw_sync_enabled=data.get("tts_jaw_sync_enabled", True),
                tts_jaw_sync_sensitivity=float(data.get("tts_jaw_sync_sensitivity", 1.0)),
                tts_jaw_sync_smoothing=float(data.get("tts_jaw_sync_smoothing", 0.3)),
                tts_jaw_sync_threshold=float(data.get("tts_jaw_sync_threshold", 0.02)),
                tts_audio_device_index=data.get("tts_audio_device_index"),
                tts_audio_device_name=data.get("tts_audio_device_name"),
                # TTS effects
                tts_effects_enabled=data.get("tts_effects_enabled", True),
                tts_effect_preset=data.get("tts_effect_preset", "demon"),
                tts_pitch_shift=float(data.get("tts_pitch_shift", -10.0)),
                tts_speed_factor=float(data.get("tts_speed_factor", 0.8)),
                tts_reverb_amount=float(data.get("tts_reverb_amount", 0.4)),
                tts_distortion=float(data.get("tts_distortion", 0.0)),
                # Metadata
                version=version,
                last_updated=data.get("last_updated", datetime.now(UTC).isoformat()),
            )

            # Validate settings
            validation_errors = settings.validate()
            if validation_errors:
                self.logger.error(
                    f"Loaded settings contain invalid values: {', '.join(validation_errors)}"
                )
                self.logger.warning("Using default values for invalid settings")
                # Continue with partially valid settings (invalid fields use defaults)

            return settings

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse settings file (corrupt JSON): {e}")
            self.logger.warning("Starting with default settings")
            return None
        except Exception as e:
            self.logger.error(f"Error loading persisted settings: {e}", exc_info=True)
            return None

    def save(self, settings: PersistentSettings) -> bool:
        """
        Save settings to disk.

        Args:
            settings: Settings to persist

        Returns:
            True if saved successfully, False otherwise
        """
        # Update timestamp
        settings.last_updated = datetime.now(UTC).isoformat()

        # Validate before saving
        validation_errors = settings.validate()
        if validation_errors:
            self.logger.error(
                f"Cannot save invalid settings: {', '.join(validation_errors)}"
            )
            return False

        try:
            # Convert to dictionary
            data = asdict(settings)

            # Write to temporary file first (atomic write)
            temp_file = self.settings_file.with_suffix(".tmp")
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                f.write("\n")  # Add trailing newline

            # Atomically replace old file with new file
            temp_file.replace(self.settings_file)

            self.logger.info(f"Settings saved to {self.settings_file}")
            return True

        except PermissionError as e:
            self.logger.error(f"Permission denied writing settings file: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Error saving settings: {e}", exc_info=True)
            return False

    def reset_to_defaults(self) -> bool:
        """
        Reset settings to defaults by deleting the persisted settings file.

        Returns:
            True if reset successfully, False otherwise
        """
        try:
            if self.settings_file.exists():
                self.settings_file.unlink()
                self.logger.info("Settings reset to defaults (file deleted)")
            else:
                self.logger.info("No settings file to delete (already at defaults)")
            return True
        except Exception as e:
            self.logger.error(f"Error resetting settings: {e}", exc_info=True)
            return False

    def create_backup(self) -> Path | None:
        """
        Create a backup of the current settings file.

        Returns:
            Path to backup file if successful, None otherwise
        """
        if not self.settings_file.exists():
            self.logger.warning("No settings file to backup")
            return None

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = self.config_dir / f"settings_backup_{timestamp}.json"

            with open(self.settings_file, encoding="utf-8") as src:
                data = src.read()

            with open(backup_file, "w", encoding="utf-8") as dst:
                dst.write(data)

            self.logger.info(f"Settings backup created: {backup_file}")
            return backup_file

        except Exception as e:
            self.logger.error(f"Error creating settings backup: {e}", exc_info=True)
            return None
