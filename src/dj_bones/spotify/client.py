"""Spotify client for managing playback and audio analysis."""

import logging
from pathlib import Path
from typing import Any, Optional

import spotipy
from spotipy.oauth2 import SpotifyOAuth

from dj_bones.config.settings import Settings
from dj_bones.spotify.cache import SpotifyCache


class SpotifyClient:
    """
    Client for interacting with Spotify API.

    Handles authentication, playback control, and audio analysis
    for coordinating music with servo movements.
    """

    def __init__(self, settings: Settings) -> None:
        """
        Initialize the Spotify client.

        Args:
            settings: Application settings containing Spotify configuration

        Raises:
            ValueError: If Spotify credentials are missing
        """
        self.logger = logging.getLogger(__name__)
        self.settings = settings

        # Validate configuration
        errors = settings.validate()
        if errors:
            error_msg = "Spotify configuration errors:\n" + "\n".join(f"  - {e}" for e in errors)
            self.logger.error(error_msg)
            raise ValueError(error_msg)

        # Set up cache path
        cache_path = settings.cache_dir / ".spotify_cache"

        # Initialize Spotify client
        try:
            auth_manager = SpotifyOAuth(
                client_id=settings.spotify.client_id,
                client_secret=settings.spotify.client_secret,
                redirect_uri=settings.spotify.redirect_uri,
                scope=settings.spotify.scope,
                cache_path=str(cache_path),
                open_browser=False,  # Don't auto-open browser (better for headless)
            )
            self.client = spotipy.Spotify(auth_manager=auth_manager)
            self.logger.info("Spotify client initialized successfully")

            # Test connection and handle initial auth
            try:
                user = self.client.current_user()
                self.logger.info(f"Authenticated as Spotify user: {user['display_name']}")
            except Exception as auth_error:
                # Likely needs initial authorization
                self.logger.warning(
                    "Spotify authorization required. "
                    "On first run, you'll need to:\n"
                    "  1. Visit the URL printed above\n"
                    "  2. Authorize the application\n"
                    "  3. Copy the full redirect URL from your browser\n"
                    "  4. Paste it when prompted\n"
                    "After initial auth, the token will be cached."
                )
                raise

        except Exception as e:
            self.logger.error(f"Failed to initialize Spotify client: {e}")
            raise

        # Initialize caching layer to prevent rate limiting
        self._cache = SpotifyCache(
            spotify_client=self,
            playback_ttl=settings.spotify.cache_playback_ttl,
            devices_ttl=settings.spotify.cache_devices_ttl,
            features_ttl=settings.spotify.cache_features_ttl,
        )
        self.logger.info("Spotify cache layer initialized")

    def get_devices(self) -> list[dict[str, Any]]:
        """
        Get list of available Spotify devices (cached).

        This method uses the caching layer to prevent rate limiting.
        For uncached access, use _get_devices_uncached().

        Returns:
            List of device dictionaries with id, name, type, and is_active fields
        """
        return self._cache.get_devices()

    def _get_devices_uncached(self) -> list[dict[str, Any]]:
        """
        Get list of available Spotify devices (direct API call, bypasses cache).

        This is used internally by the cache layer. Most code should use
        get_devices() instead.

        Returns:
            List of device dictionaries with id, name, type, and is_active fields
        """
        try:
            devices_response = self.client.devices()
            devices = devices_response.get("devices", [])
            return devices  # type: ignore[return-value]
        except Exception as e:
            self.logger.error(f"Failed to get devices: {e}")
            return []

    def get_active_device(self) -> Optional[dict[str, Any]]:
        """
        Get the currently active Spotify device.

        Returns:
            Device dictionary if one is active, None otherwise
        """
        devices = self.get_devices()
        for device in devices:
            if device.get("is_active"):
                return device  # type: ignore[return-value]
        return None

    def get_current_playback(self) -> Optional[dict[str, Any]]:
        """
        Get information about the user's current playback (cached).

        This method uses the caching layer to prevent rate limiting.
        For uncached access, use _get_current_playback_uncached().

        Returns:
            Dictionary containing playback information, or None if nothing is playing
        """
        return self._cache.get_current_playback()

    def _get_current_playback_uncached(self) -> Optional[dict[str, Any]]:
        """
        Get information about the user's current playback (direct API call, bypasses cache).

        This is used internally by the cache layer. Most code should use
        get_current_playback() instead.

        Returns:
            Dictionary containing playback information, or None if nothing is playing
        """
        try:
            playback = self.client.current_playback()
            return playback  # type: ignore[return-value]
        except Exception as e:
            self.logger.error(f"Failed to get current playback: {e}")
            return None

    def get_currently_playing_track(self) -> Optional[dict[str, Any]]:
        """
        Get the currently playing track.

        Returns:
            Dictionary containing track information, or None if nothing is playing
        """
        try:
            current = self.client.currently_playing()
            if current and current["item"]:
                return current["item"]  # type: ignore[return-value]
            return None
        except Exception as e:
            self.logger.error(f"Failed to get currently playing track: {e}")
            return None

    def get_audio_features(self, track_id: str) -> Optional[dict[str, Any]]:
        """
        Get audio features for a track (cached).

        Audio features include tempo, energy, danceability, etc.
        which can be used to coordinate servo movements.

        This method uses the caching layer to prevent rate limiting.
        For uncached access, use _get_audio_features_uncached().

        Args:
            track_id: Spotify track ID

        Returns:
            Dictionary containing audio features, or None on error
        """
        return self._cache.get_audio_features(track_id)

    def _get_audio_features_uncached(self, track_id: str) -> Optional[dict[str, Any]]:
        """
        Get audio features for a track (direct API call, bypasses cache).

        This is used internally by the cache layer. Most code should use
        get_audio_features() instead.

        Args:
            track_id: Spotify track ID

        Returns:
            Dictionary containing audio features, or None on error
        """
        try:
            features = self.client.audio_features([track_id])
            if features and features[0]:
                return features[0]  # type: ignore[return-value]
            return None
        except Exception as e:
            self.logger.error(f"Failed to get audio features for track {track_id}: {e}")
            return None

    def get_audio_analysis(self, track_id: str) -> Optional[dict[str, Any]]:
        """
        Get detailed audio analysis for a track.

        Includes beats, bars, sections, and segments for precise timing.

        Args:
            track_id: Spotify track ID

        Returns:
            Dictionary containing audio analysis, or None on error
        """
        try:
            analysis = self.client.audio_analysis(track_id)
            return analysis  # type: ignore[return-value]
        except Exception as e:
            self.logger.error(f"Failed to get audio analysis for track {track_id}: {e}")
            return None

    def play(self) -> bool:
        """
        Resume playback.

        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.start_playback()
            self.logger.info("Playback started")
            # Invalidate cache to get fresh playback state
            self._cache.invalidate_playback()
            return True
        except Exception as e:
            self.logger.error(f"Failed to start playback: {e}")
            return False

    def pause(self) -> bool:
        """
        Pause playback.

        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.pause_playback()
            self.logger.info("Playback paused")
            # Invalidate cache to get fresh playback state
            self._cache.invalidate_playback()
            return True
        except Exception as e:
            self.logger.error(f"Failed to pause playback: {e}")
            return False

    def next_track(self) -> bool:
        """
        Skip to next track.

        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.next_track()
            self.logger.info("Skipped to next track")
            # Invalidate cache to get fresh playback state
            self._cache.invalidate_playback()
            return True
        except Exception as e:
            self.logger.error(f"Failed to skip track: {e}")
            return False

    def previous_track(self) -> bool:
        """
        Skip to previous track.

        Returns:
            True if successful, False otherwise
        """
        try:
            self.client.previous_track()
            self.logger.info("Skipped to previous track")
            # Invalidate cache to get fresh playback state
            self._cache.invalidate_playback()
            return True
        except Exception as e:
            self.logger.error(f"Failed to go to previous track: {e}")
            return False

    def set_volume(self, volume_percent: int) -> bool:
        """
        Set playback volume.

        Args:
            volume_percent: Volume level (0-100)

        Returns:
            True if successful, False otherwise
        """
        if not 0 <= volume_percent <= 100:
            self.logger.error(f"Invalid volume: {volume_percent} (must be 0-100)")
            return False

        try:
            self.client.volume(volume_percent)
            self.logger.info(f"Volume set to {volume_percent}%")
            return True
        except Exception as e:
            self.logger.error(f"Failed to set volume: {e}")
            return False

    def get_cache_stats(self) -> dict[str, Any]:
        """
        Get cache statistics for monitoring.

        Returns:
            Dictionary with cache hit/miss counts and rates
        """
        return self._cache.get_stats()

    def invalidate_cache(self) -> None:
        """Invalidate all cached data to force fresh API calls."""
        self._cache.invalidate_all()
