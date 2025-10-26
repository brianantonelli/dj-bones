"""Automatic spooky announcements for track changes and startup."""

import logging
import random
import time
from threading import Lock
from typing import Optional

from dj_bones.spotify.client import SpotifyClient
from dj_bones.tts.speech_controller import SpeechController


class Announcer:
    """
    Automatic spooky announcements for DJ Bones.

    Generates and speaks spooky announcements when:
    - A new track starts playing
    - DJ Bones first starts up (if music is already playing)

    Features cooldown to prevent too frequent announcements.
    """

    # Spooky track announcement templates (all include artist and track)
    TRACK_ANNOUNCEMENTS = [
        "Beware... now rising from the grave... {track} by {artist}",
        "The spirits have chosen... {track}... from the dark realm of {artist}",
        "Listen closely mortals... {artist} brings you {track}",
        "From beyond the veil... {artist} haunts you with {track}",
        "Awaken to the sounds of {artist}... playing {track}",
        "The darkness demands... {track} by {artist}",
        "Creeping from the shadows... {artist} with {track}",
        "Summoning the haunting melodies of {track} by {artist}",
        "Your spine will tingle to {artist}... {track}",
        "Emerging from the crypt... {artist} performs {track}",
        "The bones are rattling to {artist}... {track}",
        "Welcome foolish mortals... to {track} by {artist}",
        "From the depths of the underworld... {artist} presents {track}",
        "Hear the whispers of the damned... {artist} playing {track}",
        "The witching hour brings... {artist} with {track}",
    ]

    # Startup announcements (when DJ Bones first starts)
    STARTUP_ANNOUNCEMENTS = [
        "DJ Bones awakens... ready to haunt your Halloween",
        "The skeleton DJ rises from eternal slumber",
        "Greetings from the underworld... DJ Bones is alive",
        "DJ Bones emerges from the tomb... let the haunting begin",
        "The dead have risen... and DJ Bones is spinning the tracks",
        "From beyond the grave... DJ Bones is here",
        "Beware mortals... DJ Bones has awakened",
        "The crypt doors creak open... DJ Bones is ready",
    ]

    def __init__(
        self,
        spotify_client: SpotifyClient,
        speech_controller: SpeechController,
        enabled: bool = True,
        startup_enabled: bool = True,
        min_interval_seconds: float = 10.0,
    ) -> None:
        """
        Initialize the announcer.

        Args:
            spotify_client: Spotify client for track information
            speech_controller: Speech controller for TTS
            enabled: Whether announcements are enabled
            startup_enabled: Whether to announce on startup
            min_interval_seconds: Minimum seconds between announcements
        """
        self.logger = logging.getLogger(__name__)
        self.spotify = spotify_client
        self.speech = speech_controller

        # Configuration
        self.enabled = enabled
        self.startup_enabled = startup_enabled
        self.min_interval_seconds = min_interval_seconds

        # State tracking
        self._lock = Lock()
        self._current_track_id: Optional[str] = None
        self._last_announcement_time: float = 0.0
        self._startup_announced = False
        self._last_announcement_text: Optional[str] = None

        self.logger.info(
            f"Announcer initialized: enabled={enabled}, "
            f"startup_enabled={startup_enabled}, "
            f"min_interval={min_interval_seconds}s"
        )

    def check_and_announce(self, track_id: Optional[str], track_name: Optional[str],
                          artist: Optional[str], is_startup: bool = False) -> bool:
        """
        Check if announcement should be made and announce if appropriate.

        Args:
            track_id: Current track ID
            track_name: Current track name
            artist: Current artist(s)
            is_startup: Whether this is a startup announcement

        Returns:
            True if announcement was made, False otherwise
        """
        if not self.enabled:
            return False

        with self._lock:
            # Handle startup announcement
            if is_startup and self.startup_enabled and not self._startup_announced:
                return self._announce_startup()

            # Don't announce if no track info
            if not track_id or not track_name or not artist:
                return False

            # Check if track changed
            if track_id == self._current_track_id:
                return False

            # Check cooldown
            current_time = time.time()
            if current_time - self._last_announcement_time < self.min_interval_seconds:
                self.logger.debug(
                    f"Announcement cooldown active "
                    f"({current_time - self._last_announcement_time:.1f}s elapsed)"
                )
                # Still update current track ID to prevent multiple attempts
                self._current_track_id = track_id
                return False

            # Check if speech controller is busy
            if self.speech.is_speaking():
                self.logger.debug("Speech controller busy, skipping announcement")
                # Update track ID to prevent retrying immediately
                self._current_track_id = track_id
                return False

            # Make announcement
            self._current_track_id = track_id
            return self._announce_track(track_name, artist)

    def _announce_startup(self) -> bool:
        """
        Make a startup announcement.

        Returns:
            True if announcement was made successfully
        """
        try:
            announcement = random.choice(self.STARTUP_ANNOUNCEMENTS)
            self.logger.info(f"Startup announcement: {announcement}")

            success = self.speech.speak(announcement)
            if success:
                self._startup_announced = True
                self._last_announcement_time = time.time()
                self._last_announcement_text = announcement

            return success

        except Exception as e:
            self.logger.error(f"Failed to make startup announcement: {e}", exc_info=True)
            return False

    def _clean_track_name(self, track_name: str) -> str:
        """
        Clean track name by removing version info and extras.

        Args:
            track_name: Original track name

        Returns:
            Cleaned track name
        """
        import re
        # Remove common suffixes in parentheses or dashes
        patterns = [
            r'\s*[-–]\s*(Single Version|Album Version|Remaster|Remastered|Radio Edit|Extended|Live).*$',
            r'\s*\((Single Version|Album Version|Remaster|Remastered|Radio Edit|Extended|Live)[^\)]*\)',
            r'\s*\(feat\..*\)',  # Remove featured artists from track name
            r'\s*\[.*\]',  # Remove anything in square brackets
        ]

        cleaned = track_name
        for pattern in patterns:
            cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)

        return cleaned.strip()

    def _announce_track(self, track_name: str, artist: str) -> bool:
        """
        Announce a track change.

        Args:
            track_name: Track name
            artist: Artist name(s)

        Returns:
            True if announcement was made successfully
        """
        try:
            # Clean track name
            clean_track = self._clean_track_name(track_name)

            # Select random template
            template = random.choice(self.TRACK_ANNOUNCEMENTS)

            # Format announcement
            announcement = template.format(track=clean_track, artist=artist)

            self.logger.info(f"Track announcement: {announcement}")

            # Speak announcement
            success = self.speech.speak(announcement)
            if success:
                self._last_announcement_time = time.time()
                self._last_announcement_text = announcement

            return success

        except Exception as e:
            self.logger.error(f"Failed to announce track: {e}", exc_info=True)
            return False

    def set_enabled(self, enabled: bool) -> None:
        """
        Enable or disable announcements.

        Args:
            enabled: Whether to enable announcements
        """
        with self._lock:
            self.enabled = enabled
            self.logger.info(f"Announcements {'enabled' if enabled else 'disabled'}")

    def set_startup_enabled(self, enabled: bool) -> None:
        """
        Enable or disable startup announcements.

        Args:
            enabled: Whether to enable startup announcements
        """
        with self._lock:
            self.startup_enabled = enabled
            self.logger.info(f"Startup announcements {'enabled' if enabled else 'disabled'}")

    def set_min_interval(self, seconds: float) -> None:
        """
        Set minimum interval between announcements.

        Args:
            seconds: Minimum seconds between announcements
        """
        with self._lock:
            self.min_interval_seconds = max(0.0, seconds)
            self.logger.info(f"Announcement interval set to {seconds}s")

    def get_last_announcement(self) -> Optional[str]:
        """
        Get the last announcement text.

        Returns:
            Last announcement text or None
        """
        with self._lock:
            return self._last_announcement_text

    def reset(self) -> None:
        """Reset announcer state."""
        with self._lock:
            self._current_track_id = None
            self._last_announcement_time = 0.0
            self._startup_announced = False
            self._last_announcement_text = None
            self.logger.info("Announcer reset")
