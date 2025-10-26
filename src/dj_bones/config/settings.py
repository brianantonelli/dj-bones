"""Application settings and configuration management."""

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Self

from dotenv import load_dotenv

from dj_bones.config.persistence import PersistentSettings, SettingsPersistence

logger = logging.getLogger(__name__)


@dataclass
class ServoConfig:
    """Configuration for servo controller."""

    i2c_address: int = 0x40  # Default PCA9685 I2C address
    frequency: int = 50  # PWM frequency in Hz (50Hz for servos)
    min_pulse: int = 150  # Minimum pulse length (out of 4096)
    max_pulse: int = 600  # Maximum pulse length (out of 4096)
    num_channels: int = 16  # PCA9685 has 16 channels


@dataclass
class JawServoConfig:
    """Configuration for jaw servo audio synchronization."""

    channel: int = 0  # Servo channel for jaw (0-15)
    closed_angle: float = 90.0  # Jaw closed position in degrees
    open_angle: float = 120.0  # Jaw open position in degrees
    sync_mode: str = "combo"  # Sync mode: beat, loudness, or combo
    latency_compensation_ms: int = 150  # Network/processing latency in ms


@dataclass
class SpotifyConfig:
    """Configuration for Spotify integration."""

    client_id: str = ""
    client_secret: str = ""
    redirect_uri: str = "http://127.0.0.1:8888/callback"
    scope: str = "user-read-playback-state user-modify-playback-state user-read-currently-playing"
    # Cache configuration (TTL in seconds)
    cache_playback_ttl: float = 2.0  # Playback data changes frequently
    cache_devices_ttl: float = 10.0  # Devices change infrequently
    cache_features_ttl: float = 300.0  # Audio features are immutable per track (5 min)


@dataclass
class BluetoothConfig:
    """Configuration for Bluetooth speaker."""

    device_mac: str = ""  # MAC address of paired Bluetooth speaker (e.g., "00:00:00:00:8F:FD")


@dataclass
class TTSConfig:
    """Configuration for text-to-speech system."""

    voice_model_path: Path = field(
        default_factory=lambda: (
            Path.home() / ".cache" / "dj-bones" / "voices" / "en_US-lessac-medium"
        )
    )
    audio_device_name: str = ""  # Empty means use default device
    audio_device_index: int = -1  # -1 means use default device
    jaw_sync_enabled: bool = True
    jaw_sync_sensitivity: float = 1.0  # Multiplier for jaw movement (0.5-2.0)
    jaw_sync_smoothing: float = 0.3  # Smoothing factor for jaw movement (0.0-1.0)
    jaw_sync_threshold: float = 0.02  # Amplitude threshold to trigger jaw open (0.0-1.0)

    # Audio effects for spooky voice
    enable_effects: bool = True  # Enable audio effects processing
    effect_preset: str = "demon"  # Preset: normal, deep_voice, ghost, robot, demon
    pitch_shift: float = -10.0  # Semitones (-12 to 12, negative = deeper/creepier)
    speed_factor: float = 0.8  # Playback speed (0.5-1.5, lower = slower/more ominous)
    reverb_amount: float = 0.4  # Reverb/echo effect (0-1, higher = more haunted)
    distortion: float = 0.0  # Distortion/bit crushing (0-1, robot/skeletal effect)


@dataclass
class AnnouncementConfig:
    """Configuration for automatic announcements."""

    enabled: bool = True  # Enable automatic announcements
    startup_enabled: bool = True  # Announce when DJ Bones first starts
    min_interval_seconds: float = 10.0  # Minimum seconds between announcements


@dataclass
class Settings:
    """Main application settings."""

    servo: ServoConfig = field(default_factory=ServoConfig)
    spotify: SpotifyConfig = field(default_factory=SpotifyConfig)
    jaw: JawServoConfig = field(default_factory=JawServoConfig)
    bluetooth: BluetoothConfig = field(default_factory=BluetoothConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    announcements: AnnouncementConfig = field(default_factory=AnnouncementConfig)
    config_dir: Path = field(default_factory=lambda: Path.home() / ".config" / "dj-bones")
    cache_dir: Path = field(default_factory=lambda: Path.home() / ".cache" / "dj-bones")
    persistence: SettingsPersistence | None = None
    persisted_settings: PersistentSettings | None = None

    @classmethod
    def load(cls, load_persisted: bool = True) -> Self:
        """
        Load settings from environment variables and persisted settings.

        Loading order (priority from highest to lowest):
        1. Environment variables (highest priority)
        2. Persisted settings from ~/.config/dj-bones/settings.json
        3. Default values (lowest priority)

        Automatically loads from .env file if present in the project root.

        Environment variables:
            SPOTIFY_CLIENT_ID: Spotify application client ID
            SPOTIFY_CLIENT_SECRET: Spotify application client secret
            SPOTIFY_REDIRECT_URI: OAuth redirect URI (optional)
            SERVO_I2C_ADDRESS: PCA9685 I2C address in hex (optional)
            SERVO_FREQUENCY: PWM frequency in Hz (optional)
            JAW_SERVO_CHANNEL: Jaw servo channel number (optional)
            JAW_CLOSED_ANGLE: Jaw closed angle in degrees (optional)
            JAW_OPEN_ANGLE: Jaw open angle in degrees (optional)
            JAW_SYNC_MODE: Sync mode - beat, loudness, or combo (optional)
            JAW_LATENCY_COMPENSATION_MS: Latency compensation in ms (optional)
            TTS_AUDIO_DEVICE_NAME: USB audio device name (optional)
            TTS_AUDIO_DEVICE_INDEX: USB audio device index (optional)
            TTS_JAW_SYNC_ENABLED: Enable TTS jaw sync (optional)
            TTS_JAW_SYNC_SENSITIVITY: Jaw sync sensitivity 0.5-2.0 (optional)
            TTS_JAW_SYNC_SMOOTHING: Jaw sync smoothing 0.0-1.0 (optional)
            TTS_JAW_SYNC_THRESHOLD: Jaw sync amplitude threshold (optional)
            TTS_ENABLE_EFFECTS: Enable audio effects (optional)
            TTS_EFFECT_PRESET: Effect preset name (optional)
            TTS_PITCH_SHIFT: Pitch shift in semitones (optional)
            TTS_SPEED_FACTOR: Speed factor 0.5-1.5 (optional)
            TTS_REVERB_AMOUNT: Reverb amount 0-1 (optional)
            TTS_DISTORTION: Distortion amount 0-1 (optional)
            ANNOUNCEMENTS_ENABLED: Enable automatic announcements (optional)
            ANNOUNCEMENTS_ON_STARTUP: Announce on startup (optional)
            ANNOUNCEMENTS_MIN_INTERVAL: Min seconds between announcements (optional)

        Args:
            load_persisted: If True, load persisted settings from disk

        Returns:
            Settings instance with loaded configuration
        """
        # Load .env file from project root (searches parent directories)
        load_dotenv()

        # Create config directory early
        config_dir = Path.home() / ".config" / "dj-bones"
        config_dir.mkdir(parents=True, exist_ok=True)

        # Load persisted settings if requested
        persisted: PersistentSettings | None = None
        if load_persisted:
            persistence = SettingsPersistence(config_dir)
            persisted = persistence.load()
            if persisted:
                logger.info("Loaded persisted settings from disk")
            else:
                logger.info("No persisted settings found, using defaults")
        else:
            logger.info("Skipping persisted settings load")

        spotify_config = SpotifyConfig(
            client_id=os.getenv("SPOTIFY_CLIENT_ID", ""),
            client_secret=os.getenv("SPOTIFY_CLIENT_SECRET", ""),
            redirect_uri=os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8888/callback"),
            cache_playback_ttl=float(os.getenv("SPOTIFY_CACHE_PLAYBACK_TTL", "2.0")),
            cache_devices_ttl=float(os.getenv("SPOTIFY_CACHE_DEVICES_TTL", "10.0")),
            cache_features_ttl=float(os.getenv("SPOTIFY_CACHE_FEATURES_TTL", "300.0")),
        )

        servo_config = ServoConfig(
            i2c_address=int(os.getenv("SERVO_I2C_ADDRESS", "0x40"), 16),
            frequency=int(os.getenv("SERVO_FREQUENCY", "50")),
        )

        # Helper function to get value with priority: env var > persisted > default
        def get_setting(env_var: str, persisted_attr: str | None, default: str) -> str:
            """Get setting with proper priority: env > persisted > default."""
            env_value = os.getenv(env_var)
            if env_value is not None:
                if persisted and persisted_attr:
                    logger.debug(f"{env_var}: using env var (overriding persisted)")
                return env_value
            if persisted and persisted_attr:
                persisted_value = getattr(persisted, persisted_attr)
                if persisted_value is not None:
                    logger.debug(f"{env_var}: using persisted value")
                    return str(persisted_value)
            return default

        jaw_config = JawServoConfig(
            channel=int(os.getenv("JAW_SERVO_CHANNEL", "0")),
            closed_angle=float(
                get_setting("JAW_CLOSED_ANGLE", "jaw_closed_angle", "90.0")
            ),
            open_angle=float(
                get_setting("JAW_OPEN_ANGLE", "jaw_open_angle", "120.0")
            ),
            sync_mode=get_setting("JAW_SYNC_MODE", "jaw_sync_mode", "combo"),
            latency_compensation_ms=int(
                get_setting("JAW_LATENCY_COMPENSATION_MS", "jaw_latency_ms", "150")
            ),
        )

        bluetooth_config = BluetoothConfig(
            device_mac=os.getenv("BLUETOOTH_DEVICE_MAC", ""),
        )

        # TTS device settings (support persisted values)
        tts_device_name = get_setting("TTS_AUDIO_DEVICE_NAME", "tts_audio_device_name", "")
        tts_device_index_str = get_setting(
            "TTS_AUDIO_DEVICE_INDEX", "tts_audio_device_index", "-1"
        )
        tts_device_index = (
            int(tts_device_index_str) if tts_device_index_str not in ["", "None"] else -1
        )

        tts_config = TTSConfig(
            audio_device_name=tts_device_name,
            audio_device_index=tts_device_index,
            jaw_sync_enabled=get_setting(
                "TTS_JAW_SYNC_ENABLED", "tts_jaw_sync_enabled", "true"
            ).lower() == "true",
            jaw_sync_sensitivity=float(
                get_setting("TTS_JAW_SYNC_SENSITIVITY", "tts_jaw_sync_sensitivity", "1.0")
            ),
            jaw_sync_smoothing=float(
                get_setting("TTS_JAW_SYNC_SMOOTHING", "tts_jaw_sync_smoothing", "0.3")
            ),
            jaw_sync_threshold=float(
                get_setting("TTS_JAW_SYNC_THRESHOLD", "tts_jaw_sync_threshold", "0.02")
            ),
            enable_effects=get_setting(
                "TTS_ENABLE_EFFECTS", "tts_effects_enabled", "true"
            ).lower() == "true",
            effect_preset=get_setting("TTS_EFFECT_PRESET", "tts_effect_preset", "demon"),
            pitch_shift=float(
                get_setting("TTS_PITCH_SHIFT", "tts_pitch_shift", "-10.0")
            ),
            speed_factor=float(
                get_setting("TTS_SPEED_FACTOR", "tts_speed_factor", "0.8")
            ),
            reverb_amount=float(
                get_setting("TTS_REVERB_AMOUNT", "tts_reverb_amount", "0.4")
            ),
            distortion=float(
                get_setting("TTS_DISTORTION", "tts_distortion", "0.0")
            ),
        )

        announcement_config = AnnouncementConfig(
            enabled=os.getenv("ANNOUNCEMENTS_ENABLED", "true").lower() == "true",
            startup_enabled=os.getenv("ANNOUNCEMENTS_ON_STARTUP", "true").lower() == "true",
            min_interval_seconds=float(os.getenv("ANNOUNCEMENTS_MIN_INTERVAL", "10.0")),
        )

        settings = cls(
            servo=servo_config,
            spotify=spotify_config,
            jaw=jaw_config,
            bluetooth=bluetooth_config,
            tts=tts_config,
            announcements=announcement_config,
            config_dir=config_dir,
        )

        # Store persistence manager and loaded settings for later use
        if load_persisted:
            settings.persistence = SettingsPersistence(config_dir)
            settings.persisted_settings = persisted

        # Ensure directories exist
        settings.config_dir.mkdir(parents=True, exist_ok=True)
        settings.cache_dir.mkdir(parents=True, exist_ok=True)

        return settings

    def validate(self) -> list[str]:
        """
        Validate configuration settings.

        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []

        if not self.spotify.client_id:
            errors.append("Spotify client ID is required (SPOTIFY_CLIENT_ID)")
        if not self.spotify.client_secret:
            errors.append("Spotify client secret is required (SPOTIFY_CLIENT_SECRET)")

        if self.servo.frequency < 40 or self.servo.frequency > 1000:
            errors.append(f"Servo frequency must be between 40-1000 Hz, got {self.servo.frequency}")

        if not 0 <= self.jaw.channel < self.servo.num_channels:
            errors.append(
                f"Jaw servo channel must be 0-{self.servo.num_channels - 1}, got {self.jaw.channel}"
            )

        if not 0 <= self.jaw.closed_angle <= 180:
            errors.append(f"Jaw closed angle must be 0-180 degrees, got {self.jaw.closed_angle}")

        if not 0 <= self.jaw.open_angle <= 180:
            errors.append(f"Jaw open angle must be 0-180 degrees, got {self.jaw.open_angle}")

        if self.jaw.closed_angle == self.jaw.open_angle:
            errors.append(
                f"Jaw open angle ({self.jaw.open_angle}) must be different from "
                f"closed angle ({self.jaw.closed_angle})"
            )

        if self.jaw.sync_mode not in ["beat", "loudness", "combo"]:
            errors.append(
                f"Jaw sync mode must be 'beat', 'loudness', or 'combo', got '{self.jaw.sync_mode}'"
            )

        return errors

    def save_current_settings(self) -> bool:
        """
        Save current runtime settings to disk.

        Returns:
            True if saved successfully, False otherwise
        """
        if not self.persistence:
            logger.warning("Cannot save settings: persistence not initialized")
            return False

        # Create PersistentSettings from current runtime configuration
        persisted = PersistentSettings(
            # Jaw sync settings
            jaw_sync_mode=self.jaw.sync_mode,
            jaw_sync_enabled=True,  # Always assume enabled if running
            jaw_closed_angle=self.jaw.closed_angle,
            jaw_open_angle=self.jaw.open_angle,
            jaw_sensitivity=1.0,  # Not currently tracked in runtime
            jaw_latency_ms=self.jaw.latency_compensation_ms,
            # TTS settings
            tts_jaw_sync_enabled=self.tts.jaw_sync_enabled,
            tts_jaw_sync_sensitivity=self.tts.jaw_sync_sensitivity,
            tts_jaw_sync_smoothing=self.tts.jaw_sync_smoothing,
            tts_jaw_sync_threshold=self.tts.jaw_sync_threshold,
            tts_audio_device_index=(
                self.tts.audio_device_index if self.tts.audio_device_index >= 0 else None
            ),
            tts_audio_device_name=(
                self.tts.audio_device_name if self.tts.audio_device_name else None
            ),
            # TTS effects
            tts_effects_enabled=self.tts.enable_effects,
            tts_effect_preset=self.tts.effect_preset,
            tts_pitch_shift=self.tts.pitch_shift,
            tts_speed_factor=self.tts.speed_factor,
            tts_reverb_amount=self.tts.reverb_amount,
            tts_distortion=self.tts.distortion,
        )

        success = self.persistence.save(persisted)
        if success:
            self.persisted_settings = persisted
            logger.info("Current settings saved to disk")
        return success

    def reset_to_defaults(self) -> bool:
        """
        Reset persisted settings to defaults.

        Returns:
            True if reset successfully, False otherwise
        """
        if not self.persistence:
            logger.warning("Cannot reset settings: persistence not initialized")
            return False

        return self.persistence.reset_to_defaults()

    def get_current_persistent_settings(self) -> PersistentSettings | None:
        """
        Get the currently loaded persistent settings.

        Returns:
            PersistentSettings instance or None if not loaded
        """
        return self.persisted_settings
