"""Shared state manager for coordinating between main app and web server."""

import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class ServoStatus:
    """Status information for a single servo."""

    channel: int
    angle: Optional[float] = None
    is_active: bool = False
    last_updated: Optional[datetime] = None


@dataclass
class PlaybackStatus:
    """Current Spotify playback status."""

    is_playing: bool = False
    track_name: Optional[str] = None
    artist: Optional[str] = None
    album: Optional[str] = None
    album_art_url: Optional[str] = None
    progress_ms: int = 0
    duration_ms: int = 0
    device_name: Optional[str] = None
    last_updated: Optional[datetime] = None


@dataclass
class AudioFeatures:
    """Audio features for the current track."""

    tempo: Optional[float] = None
    energy: Optional[float] = None
    danceability: Optional[float] = None
    valence: Optional[float] = None
    loudness: Optional[float] = None


@dataclass
class JawSyncStatus:
    """Status of jaw synchronization system."""

    enabled: bool = False
    sync_mode: str = "combo"  # beat, loudness, or combo
    current_angle: float = 0.0
    target_angle: float = 0.0
    jaw_closed_angle: float = 0.0
    jaw_open_angle: float = 90.0
    latency_compensation_ms: int = 100
    current_bpm: Optional[float] = None
    beat_confidence: Optional[float] = None
    segment_loudness: Optional[float] = None
    is_on_beat: bool = False
    audio_features: AudioFeatures = field(default_factory=AudioFeatures)
    last_updated: Optional[datetime] = None


@dataclass
class TTSStatus:
    """Status of text-to-speech system."""

    is_speaking: bool = False
    current_text: Optional[str] = None
    progress_percent: float = 0.0
    voice_model: str = "en_US-lessac-medium"
    audio_device: Optional[str] = None
    jaw_sync_enabled: bool = True
    last_updated: Optional[datetime] = None


@dataclass
class BluetoothStatus:
    """Status of Bluetooth audio device connection."""

    available: bool = False
    connected: bool = False
    device_name: Optional[str] = None
    device_mac: Optional[str] = None
    battery_level: Optional[int] = None
    is_audio_sink: bool = False
    error: Optional[str] = None
    last_updated: Optional[datetime] = None


@dataclass
class ApplicationState:
    """Thread-safe shared state for DJ Bones application."""

    spotify_connected: bool = False
    servo_controller_ready: bool = False
    playback: PlaybackStatus = field(default_factory=PlaybackStatus)
    servos: dict[int, ServoStatus] = field(default_factory=dict)
    devices: list[dict[str, Any]] = field(default_factory=list)
    jaw_sync: JawSyncStatus = field(default_factory=JawSyncStatus)
    tts: TTSStatus = field(default_factory=TTSStatus)
    bluetooth: BluetoothStatus = field(default_factory=BluetoothStatus)
    error_message: Optional[str] = None
    started_at: datetime = field(default_factory=datetime.now)

    def __post_init__(self) -> None:
        """Initialize thread lock."""
        self._lock = threading.RLock()
        self.logger = logging.getLogger(__name__)

    def update_playback(
        self,
        is_playing: bool = False,
        track_name: Optional[str] = None,
        artist: Optional[str] = None,
        album: Optional[str] = None,
        album_art_url: Optional[str] = None,
        progress_ms: int = 0,
        duration_ms: int = 0,
        device_name: Optional[str] = None,
    ) -> None:
        """
        Update playback status in a thread-safe manner.

        Args:
            is_playing: Whether music is currently playing
            track_name: Current track name
            artist: Current artist(s)
            album: Current album name
            album_art_url: URL to album artwork
            progress_ms: Current playback position in milliseconds
            duration_ms: Total track duration in milliseconds
            device_name: Name of active playback device
        """
        with self._lock:
            self.playback = PlaybackStatus(
                is_playing=is_playing,
                track_name=track_name,
                artist=artist,
                album=album,
                album_art_url=album_art_url,
                progress_ms=progress_ms,
                duration_ms=duration_ms,
                device_name=device_name,
                last_updated=datetime.now(),
            )
            self.logger.debug(f"Playback updated: {track_name} by {artist}")

    def update_servo(self, channel: int, angle: float, is_active: bool = True) -> None:
        """
        Update servo status in a thread-safe manner.

        Args:
            channel: Servo channel number
            angle: Current servo angle
            is_active: Whether the servo is currently active
        """
        with self._lock:
            self.servos[channel] = ServoStatus(
                channel=channel,
                angle=angle,
                is_active=is_active,
                last_updated=datetime.now(),
            )
            self.logger.debug(f"Servo {channel} updated: {angle} degrees")

    def update_devices(self, devices: list[dict[str, Any]]) -> None:
        """
        Update Spotify devices list in a thread-safe manner.

        Args:
            devices: List of Spotify device dictionaries
        """
        with self._lock:
            self.devices = devices
            self.logger.debug(f"Devices updated: {len(devices)} device(s)")

    def set_spotify_connected(self, connected: bool) -> None:
        """
        Set Spotify connection status.

        Args:
            connected: Whether Spotify is connected
        """
        with self._lock:
            self.spotify_connected = connected
            self.logger.info(f"Spotify connection status: {connected}")

    def set_servo_controller_ready(self, ready: bool) -> None:
        """
        Set servo controller status.

        Args:
            ready: Whether servo controller is ready
        """
        with self._lock:
            self.servo_controller_ready = ready
            self.logger.info(f"Servo controller status: {ready}")

    def set_error(self, error: Optional[str]) -> None:
        """
        Set or clear error message.

        Args:
            error: Error message or None to clear
        """
        with self._lock:
            self.error_message = error
            if error:
                self.logger.error(f"Error set: {error}")

    def update_jaw_sync(
        self,
        enabled: Optional[bool] = None,
        sync_mode: Optional[str] = None,
        current_angle: Optional[float] = None,
        target_angle: Optional[float] = None,
        jaw_closed_angle: Optional[float] = None,
        jaw_open_angle: Optional[float] = None,
        latency_compensation_ms: Optional[int] = None,
        current_bpm: Optional[float] = None,
        beat_confidence: Optional[float] = None,
        segment_loudness: Optional[float] = None,
        is_on_beat: Optional[bool] = None,
        audio_features: Optional[AudioFeatures] = None,
    ) -> None:
        """
        Update jaw sync status in a thread-safe manner.

        Args:
            enabled: Whether jaw sync is enabled
            sync_mode: Sync mode (beat/loudness/combo)
            current_angle: Current jaw servo angle
            target_angle: Target jaw servo angle
            jaw_closed_angle: Jaw closed angle configuration
            jaw_open_angle: Jaw open angle configuration
            latency_compensation_ms: Latency compensation in milliseconds
            current_bpm: Current BPM from audio analysis
            beat_confidence: Beat detection confidence
            segment_loudness: Current segment loudness
            is_on_beat: Whether currently on a beat
            audio_features: Audio features for current track
        """
        with self._lock:
            if enabled is not None:
                self.jaw_sync.enabled = enabled
            if sync_mode is not None:
                self.jaw_sync.sync_mode = sync_mode
            if current_angle is not None:
                self.jaw_sync.current_angle = current_angle
            if target_angle is not None:
                self.jaw_sync.target_angle = target_angle
            if jaw_closed_angle is not None:
                self.jaw_sync.jaw_closed_angle = jaw_closed_angle
            if jaw_open_angle is not None:
                self.jaw_sync.jaw_open_angle = jaw_open_angle
            if latency_compensation_ms is not None:
                self.jaw_sync.latency_compensation_ms = latency_compensation_ms
            if current_bpm is not None:
                self.jaw_sync.current_bpm = current_bpm
            if beat_confidence is not None:
                self.jaw_sync.beat_confidence = beat_confidence
            if segment_loudness is not None:
                self.jaw_sync.segment_loudness = segment_loudness
            if is_on_beat is not None:
                self.jaw_sync.is_on_beat = is_on_beat
            if audio_features is not None:
                self.jaw_sync.audio_features = audio_features
            self.jaw_sync.last_updated = datetime.now()
            self.logger.debug("Jaw sync status updated")

    def update_tts(
        self,
        is_speaking: Optional[bool] = None,
        current_text: Optional[str] = None,
        progress_percent: Optional[float] = None,
        voice_model: Optional[str] = None,
        audio_device: Optional[str] = None,
        jaw_sync_enabled: Optional[bool] = None,
    ) -> None:
        """
        Update TTS status in a thread-safe manner.

        Args:
            is_speaking: Whether TTS is currently speaking
            current_text: Text being spoken
            progress_percent: Progress percentage (0-100)
            voice_model: Voice model being used
            audio_device: Audio device name
            jaw_sync_enabled: Whether jaw sync is enabled
        """
        with self._lock:
            if is_speaking is not None:
                self.tts.is_speaking = is_speaking
            if current_text is not None:
                self.tts.current_text = current_text
            if progress_percent is not None:
                self.tts.progress_percent = progress_percent
            if voice_model is not None:
                self.tts.voice_model = voice_model
            if audio_device is not None:
                self.tts.audio_device = audio_device
            if jaw_sync_enabled is not None:
                self.tts.jaw_sync_enabled = jaw_sync_enabled
            self.tts.last_updated = datetime.now()
            self.logger.debug("TTS status updated")

    def update_bluetooth(
        self,
        available: Optional[bool] = None,
        connected: Optional[bool] = None,
        device_name: Optional[str] = None,
        device_mac: Optional[str] = None,
        battery_level: Optional[int] = None,
        is_audio_sink: Optional[bool] = None,
        error: Optional[str] = None,
    ) -> None:
        """
        Update Bluetooth status in a thread-safe manner.

        Args:
            available: Whether bluetoothctl is available
            connected: Whether a device is connected
            device_name: Connected device name
            device_mac: Connected device MAC address
            battery_level: Battery level (0-100) if available
            is_audio_sink: Whether device is an audio sink
            error: Error message if any
        """
        with self._lock:
            if available is not None:
                self.bluetooth.available = available
            if connected is not None:
                self.bluetooth.connected = connected
            if device_name is not None:
                self.bluetooth.device_name = device_name
            if device_mac is not None:
                self.bluetooth.device_mac = device_mac
            if battery_level is not None:
                self.bluetooth.battery_level = battery_level
            if is_audio_sink is not None:
                self.bluetooth.is_audio_sink = is_audio_sink
            if error is not None:
                self.bluetooth.error = error
            self.bluetooth.last_updated = datetime.now()
            self.logger.debug("Bluetooth status updated")

    def get_snapshot(self) -> dict[str, Any]:
        """
        Get a thread-safe snapshot of the entire state.

        Returns:
            Dictionary containing all state information
        """
        with self._lock:
            return {
                "spotify_connected": self.spotify_connected,
                "servo_controller_ready": self.servo_controller_ready,
                "playback": {
                    "is_playing": self.playback.is_playing,
                    "track_name": self.playback.track_name,
                    "artist": self.playback.artist,
                    "album": self.playback.album,
                    "album_art_url": self.playback.album_art_url,
                    "progress_ms": self.playback.progress_ms,
                    "duration_ms": self.playback.duration_ms,
                    "device_name": self.playback.device_name,
                    "last_updated": (
                        self.playback.last_updated.isoformat()
                        if self.playback.last_updated
                        else None
                    ),
                },
                "servos": {
                    channel: {
                        "channel": status.channel,
                        "angle": status.angle,
                        "is_active": status.is_active,
                        "last_updated": (
                            status.last_updated.isoformat() if status.last_updated else None
                        ),
                    }
                    for channel, status in self.servos.items()
                },
                "devices": self.devices,
                "jaw_sync": {
                    "enabled": self.jaw_sync.enabled,
                    "sync_mode": self.jaw_sync.sync_mode,
                    "current_angle": self.jaw_sync.current_angle,
                    "target_angle": self.jaw_sync.target_angle,
                    "jaw_closed_angle": self.jaw_sync.jaw_closed_angle,
                    "jaw_open_angle": self.jaw_sync.jaw_open_angle,
                    "latency_compensation_ms": self.jaw_sync.latency_compensation_ms,
                    "current_bpm": self.jaw_sync.current_bpm,
                    "beat_confidence": self.jaw_sync.beat_confidence,
                    "segment_loudness": self.jaw_sync.segment_loudness,
                    "is_on_beat": self.jaw_sync.is_on_beat,
                    "audio_features": {
                        "tempo": self.jaw_sync.audio_features.tempo,
                        "energy": self.jaw_sync.audio_features.energy,
                        "danceability": self.jaw_sync.audio_features.danceability,
                        "valence": self.jaw_sync.audio_features.valence,
                        "loudness": self.jaw_sync.audio_features.loudness,
                    },
                    "last_updated": (
                        self.jaw_sync.last_updated.isoformat()
                        if self.jaw_sync.last_updated
                        else None
                    ),
                },
                "tts": {
                    "is_speaking": self.tts.is_speaking,
                    "current_text": self.tts.current_text,
                    "progress_percent": self.tts.progress_percent,
                    "voice_model": self.tts.voice_model,
                    "audio_device": self.tts.audio_device,
                    "jaw_sync_enabled": self.tts.jaw_sync_enabled,
                    "last_updated": (
                        self.tts.last_updated.isoformat() if self.tts.last_updated else None
                    ),
                },
                "bluetooth": {
                    "available": self.bluetooth.available,
                    "connected": self.bluetooth.connected,
                    "device_name": self.bluetooth.device_name,
                    "device_mac": self.bluetooth.device_mac,
                    "battery_level": self.bluetooth.battery_level,
                    "is_audio_sink": self.bluetooth.is_audio_sink,
                    "error": self.bluetooth.error,
                    "last_updated": (
                        self.bluetooth.last_updated.isoformat()
                        if self.bluetooth.last_updated
                        else None
                    ),
                },
                "error_message": self.error_message,
                "uptime_seconds": (datetime.now() - self.started_at).total_seconds(),
            }


# Global shared state instance
_state: Optional[ApplicationState] = None
_state_lock = threading.Lock()


def get_state() -> ApplicationState:
    """
    Get or create the global application state instance.

    Returns:
        Global ApplicationState instance
    """
    global _state
    with _state_lock:
        if _state is None:
            _state = ApplicationState()
        return _state


def reset_state() -> None:
    """Reset the global state (primarily for testing)."""
    global _state
    with _state_lock:
        _state = None
