"""Audio synchronization controller for music-reactive servo movements."""

import logging
import time
from dataclasses import dataclass
from enum import Enum
from threading import Lock
from typing import Optional

from dj_bones.config.settings import Settings
from dj_bones.servo.controller import ServoController
from dj_bones.spotify.client import SpotifyClient


class SyncMode(Enum):
    """Audio synchronization modes for jaw servo control."""

    BEAT = "beat"  # Open jaw on beat, close between beats
    LOUDNESS = "loudness"  # Jaw opening proportional to segment loudness
    COMBO = "combo"  # Beat timing + loudness intensity (RECOMMENDED)


@dataclass
class AudioFeaturesCache:
    """Cached audio features data for a track."""

    track_id: str
    tempo: float  # BPM (beats per minute)
    energy: float  # 0.0-1.0
    danceability: float  # 0.0-1.0
    loudness: float  # dB (typically -60 to 0)
    timestamp: float  # When this was cached


class AudioSyncController:
    """
    Controls jaw servo movements synchronized to music playback.

    This controller fetches audio features (tempo, energy) from Spotify,
    tracks real-time playback position, and calculates appropriate jaw
    servo angles using BPM-based beat calculation and energy modulation.
    """

    def __init__(
        self,
        spotify_client: SpotifyClient,
        servo_controller: ServoController,
        settings: Settings,
    ) -> None:
        """
        Initialize the audio sync controller.

        Args:
            spotify_client: Initialized Spotify client
            servo_controller: Initialized servo controller
            settings: Application settings
        """
        self.logger = logging.getLogger(__name__)
        self.spotify = spotify_client
        self.servo = servo_controller
        self.settings = settings

        # Jaw servo configuration
        self.jaw_channel = settings.jaw.channel
        self.jaw_closed_angle = settings.jaw.closed_angle
        self.jaw_open_angle = settings.jaw.open_angle

        # Convert string to enum
        mode_str = settings.jaw.sync_mode.lower()
        if mode_str == "beat":
            self.sync_mode = SyncMode.BEAT
        elif mode_str == "loudness":
            self.sync_mode = SyncMode.LOUDNESS
        else:
            self.sync_mode = SyncMode.COMBO

        # State tracking
        self.current_track_id: Optional[str] = None
        self.audio_features: Optional[AudioFeaturesCache] = None
        self.last_playback_check: float = 0.0
        self.playback_started_at: float = 0.0
        self.playback_progress_ms: int = 0
        self.is_playing: bool = False
        self.last_jaw_angle: float = self.jaw_closed_angle

        # Default audio features (used when Spotify API fails)
        self.default_tempo: float = 120.0  # BPM
        self.default_energy: float = 0.5  # 0.0-1.0

        # Thread safety
        self._lock = Lock()

        # Latency compensation (network + processing)
        self.latency_compensation_ms = settings.jaw.latency_compensation_ms

        # Smoothing parameters
        self.min_movement_duration = 0.05  # Minimum 50ms between movements
        self.last_movement_time: float = 0.0

        self.logger.info(
            f"AudioSyncController initialized: channel={self.jaw_channel}, "
            f"mode={self.sync_mode.value}, angles={self.jaw_closed_angle}-{self.jaw_open_angle}"
        )

    def update(self) -> None:
        """
        Update audio sync state and servo position.

        This should be called frequently (ideally 20-50Hz) in the main loop.
        The caching layer prevents API rate limiting, so we don't need to
        manually rate limit here anymore.
        """
        current_time = time.time()

        # Still use time interpolation between API checks for smooth playback tracking
        if current_time - self.last_playback_check < 0.5:
            # Still update position based on time interpolation
            if self.is_playing:
                elapsed_ms = int((current_time - self.playback_started_at) * 1000)
                estimated_progress = self.playback_progress_ms + elapsed_ms
                self._update_jaw_position(estimated_progress)
            return

        # Check current playback state (cache layer handles rate limiting)
        try:
            playback = self.spotify.get_current_playback()
            if not playback:
                self._handle_no_playback()
                return

            is_playing = playback.get("is_playing", False)
            track = playback.get("item")
            if not track:
                self._handle_no_playback()
                return

            track_id = track["id"]
            progress_ms = playback.get("progress_ms", 0)

            # Update playback state
            with self._lock:
                self.is_playing = is_playing
                self.playback_progress_ms = progress_ms
                self.playback_started_at = current_time
                self.last_playback_check = current_time

                # Handle track change
                if track_id != self.current_track_id:
                    self.logger.info(f"Track changed to: {track['name']}")
                    self.current_track_id = track_id

            # Update jaw position if playing
            if is_playing and self.audio_features:
                self._update_jaw_position(progress_ms)
            else:
                self._set_jaw_closed()

        except Exception as e:
            self.logger.error(f"Error in audio sync update: {e}", exc_info=True)

    def _fetch_audio_features(self, track_id: str) -> None:
        """
        Fetch and cache audio features for a track.

        Uses Spotify's audio features endpoint to get tempo (BPM),
        energy, danceability, and loudness for BPM-based beat sync.

        Args:
            track_id: Spotify track ID
        """
        try:
            self.logger.info(f"Fetching audio features for track {track_id}")
            features = self.spotify.get_audio_features(track_id)

            if not features:
                self.logger.warning(
                    "No audio features available, using defaults: "
                    f"BPM={self.default_tempo}, energy={self.default_energy}"
                )
                self.audio_features = AudioFeaturesCache(
                    track_id=track_id,
                    tempo=self.default_tempo,
                    energy=self.default_energy,
                    danceability=0.5,
                    loudness=-10.0,
                    timestamp=time.time(),
                )
                return

            # Extract features
            tempo = features.get("tempo", self.default_tempo)
            energy = features.get("energy", self.default_energy)
            danceability = features.get("danceability", 0.5)
            loudness = features.get("loudness", -10.0)

            self.audio_features = AudioFeaturesCache(
                track_id=track_id,
                tempo=tempo,
                energy=energy,
                danceability=danceability,
                loudness=loudness,
                timestamp=time.time(),
            )

            self.logger.info(
                f"Audio features cached: tempo={tempo:.1f} BPM, "
                f"energy={energy:.2f}, danceability={danceability:.2f}"
            )

        except Exception as e:
            # Handle 403 errors gracefully (API deprecated)
            if "403" in str(e):
                self.logger.warning(
                    "Audio features endpoint returned 403 (possibly deprecated). "
                    f"Using defaults: BPM={self.default_tempo}, energy={self.default_energy}"
                )
            else:
                self.logger.error(f"Failed to fetch audio features: {e}", exc_info=True)

            # Use defaults so sync can continue
            self.audio_features = AudioFeaturesCache(
                track_id=track_id,
                tempo=self.default_tempo,
                energy=self.default_energy,
                danceability=0.5,
                loudness=-10.0,
                timestamp=time.time(),
            )

    def _update_jaw_position(self, progress_ms: int) -> None:
        """
        Update jaw servo position based on current playback position.

        Uses BPM-based beat calculation instead of audio analysis timestamps.

        Args:
            progress_ms: Current playback position in milliseconds
        """
        if not self.audio_features:
            return

        # Apply latency compensation
        compensated_ms = progress_ms + self.latency_compensation_ms
        position_sec = compensated_ms / 1000.0

        # Prevent too frequent updates
        current_time = time.time()
        if current_time - self.last_movement_time < self.min_movement_duration:
            return

        # Calculate target angle based on sync mode
        if self.sync_mode == SyncMode.BEAT:
            target_angle = self._calculate_bpm_beat_angle(position_sec)
        elif self.sync_mode == SyncMode.LOUDNESS:
            target_angle = self._calculate_energy_angle(position_sec)
        else:  # COMBO mode
            target_angle = self._calculate_bpm_combo_angle(position_sec)

        # Only move if angle changed significantly (reduce jitter)
        if abs(target_angle - self.last_jaw_angle) > 2.0:
            try:
                self.servo.set_angle(self.jaw_channel, target_angle)
                self.last_jaw_angle = target_angle
                self.last_movement_time = current_time
            except Exception as e:
                self.logger.error(f"Failed to set jaw angle: {e}")

    def _calculate_bpm_beat_angle(self, position_sec: float) -> float:
        """
        Calculate jaw angle based on BPM-based beat timing.

        Jaw opens on beat, closes between beats. Beats are calculated
        mathematically from tempo rather than using audio analysis.

        Args:
            position_sec: Current position in seconds

        Returns:
            Target jaw angle in degrees
        """
        if not self.audio_features:
            return self.jaw_closed_angle

        # Calculate beat interval from tempo
        beat_interval = 60.0 / self.audio_features.tempo  # seconds per beat

        # Calculate position within current beat cycle (0.0 to 1.0)
        position_in_beat = (position_sec % beat_interval) / beat_interval

        # Open jaw for first 40% of beat
        if position_in_beat < 0.4:
            # Quick open, slow close
            timing_factor = 1.0 - (position_in_beat / 0.4)  # 1.0 at start, 0.0 at 40%
            angle_range = self.jaw_open_angle - self.jaw_closed_angle
            return self.jaw_closed_angle + (angle_range * timing_factor)

        return self.jaw_closed_angle

    def _calculate_energy_angle(self, position_sec: float) -> float:
        """
        Calculate jaw angle based on track energy.

        Jaw opening is proportional to energy level (replaces loudness mode).

        Args:
            position_sec: Current position in seconds

        Returns:
            Target jaw angle in degrees
        """
        if not self.audio_features:
            return self.jaw_closed_angle

        # Use energy as opening factor (already 0.0-1.0)
        energy_factor = max(0.0, min(1.0, self.audio_features.energy))

        # Map to jaw angle
        angle_range = self.jaw_open_angle - self.jaw_closed_angle
        return self.jaw_closed_angle + (angle_range * energy_factor)

    def _calculate_bpm_combo_angle(self, position_sec: float) -> float:
        """
        Calculate jaw angle using combo mode (BPM beat timing + energy).

        Uses BPM to determine when to move, and energy to modulate
        the opening amount. This is the recommended mode.

        Args:
            position_sec: Current position in seconds

        Returns:
            Target jaw angle in degrees
        """
        if not self.audio_features:
            return self.jaw_closed_angle

        # Calculate beat interval from tempo
        beat_interval = 60.0 / self.audio_features.tempo  # seconds per beat

        # Calculate position within current beat cycle (0.0 to 1.0)
        position_in_beat = (position_sec % beat_interval) / beat_interval

        # Only open during first 40% of beat
        if position_in_beat > 0.4:
            return self.jaw_closed_angle

        # Calculate timing factor (how much to open based on beat position)
        # Quick open, slow close
        timing_factor = 1.0 - (position_in_beat / 0.4)  # 1.0 at start, 0.0 at 40%

        # Modulate by energy (minimum 30% opening for visibility)
        energy_factor = max(0.3, min(1.0, self.audio_features.energy))

        # Combine factors
        combined_factor = timing_factor * energy_factor

        # Map to jaw angle
        angle_range = self.jaw_open_angle - self.jaw_closed_angle
        return self.jaw_closed_angle + (angle_range * combined_factor)

    def _set_jaw_closed(self) -> None:
        """Set jaw to closed position."""
        if self.last_jaw_angle != self.jaw_closed_angle:
            try:
                self.servo.set_angle(self.jaw_channel, self.jaw_closed_angle)
                self.last_jaw_angle = self.jaw_closed_angle
            except Exception as e:
                self.logger.error(f"Failed to close jaw: {e}")

    def _handle_no_playback(self) -> None:
        """Handle case when nothing is playing."""
        with self._lock:
            if self.is_playing:
                self.logger.info("Playback stopped")
            self.is_playing = False
            self.current_track_id = None
            self.audio_features = None

        self._set_jaw_closed()

    def set_sync_mode(self, mode: SyncMode) -> None:
        """
        Change the synchronization mode.

        Args:
            mode: New sync mode to use
        """
        self.sync_mode = mode
        self.logger.info(f"Sync mode changed to: {mode.value}")

    def reset(self) -> None:
        """Reset controller state and close jaw."""
        with self._lock:
            self.current_track_id = None
            self.audio_features = None
            self.is_playing = False

        self._set_jaw_closed()
        self.logger.info("Audio sync controller reset")
