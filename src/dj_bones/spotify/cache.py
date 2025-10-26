"""Spotify API response caching layer to prevent rate limiting."""

import logging
import time
from dataclasses import dataclass
from threading import Lock
from typing import Any, Optional


@dataclass
class CacheEntry:
    """Cache entry with TTL-based expiration."""

    data: Any
    timestamp: float
    ttl: float

    def is_fresh(self) -> bool:
        """
        Check if cache entry is still fresh.

        Returns:
            True if entry is within TTL, False if expired
        """
        return (time.time() - self.timestamp) < self.ttl


class SpotifyCache:
    """
    Thread-safe caching layer for Spotify API responses.

    This cache prevents rate limiting by storing API responses for
    configurable TTL periods. Multiple components can safely request
    data simultaneously without triggering duplicate API calls.

    The cache is particularly important for:
    - get_current_playback(): Called by audio sync loop (~30Hz) and state update loop (2s)
    - get_devices(): Called by state update loop (2s) and web UI
    - get_audio_features(): Called when track changes
    """

    def __init__(
        self,
        spotify_client: Any,
        playback_ttl: float = 2.0,
        devices_ttl: float = 10.0,
        features_ttl: float = 300.0,
    ) -> None:
        """
        Initialize the Spotify cache.

        Args:
            spotify_client: Underlying SpotifyClient instance
            playback_ttl: TTL for playback data in seconds (default: 2.0s)
            devices_ttl: TTL for devices data in seconds (default: 10.0s)
            features_ttl: TTL for audio features in seconds (default: 300.0s / 5 min)
        """
        self.logger = logging.getLogger(__name__)
        self._spotify = spotify_client
        self._lock = Lock()

        # Cache TTL configuration
        self._playback_ttl = playback_ttl
        self._devices_ttl = devices_ttl
        self._features_ttl = features_ttl

        # Cache storage
        self._playback_cache: Optional[CacheEntry] = None
        self._devices_cache: Optional[CacheEntry] = None
        self._features_cache: dict[str, CacheEntry] = {}

        # Statistics for monitoring
        self._stats = {
            "playback_hits": 0,
            "playback_misses": 0,
            "devices_hits": 0,
            "devices_misses": 0,
            "features_hits": 0,
            "features_misses": 0,
        }

        self.logger.info(
            f"SpotifyCache initialized: playback_ttl={playback_ttl}s, "
            f"devices_ttl={devices_ttl}s, features_ttl={features_ttl}s"
        )

    def get_current_playback(self) -> Optional[dict[str, Any]]:
        """
        Get current playback information with caching.

        Returns cached data if fresh, otherwise fetches from Spotify API.
        This is the most frequently called endpoint and benefits most from caching.

        Returns:
            Playback dictionary or None if nothing is playing
        """
        with self._lock:
            # Check cache first
            if self._playback_cache and self._playback_cache.is_fresh():
                self._stats["playback_hits"] += 1
                result: Optional[dict[str, Any]] = self._playback_cache.data
                return result

            # Cache miss - fetch from API
            self._stats["playback_misses"] += 1

        # Release lock before API call (it may take time)
        try:
            data = self._spotify._get_current_playback_uncached()
        except Exception as e:
            self.logger.error(f"Failed to fetch playback from Spotify API: {e}")
            # Return stale cache if available (better than nothing)
            if self._playback_cache:
                self.logger.warning("Returning stale playback cache due to API error")
                stale_result: Optional[dict[str, Any]] = self._playback_cache.data
                return stale_result
            return None

        # Update cache
        with self._lock:
            self._playback_cache = CacheEntry(
                data=data, timestamp=time.time(), ttl=self._playback_ttl
            )

        return data

    def get_devices(self) -> list[dict[str, Any]]:
        """
        Get available Spotify devices with caching.

        Returns cached data if fresh, otherwise fetches from Spotify API.
        Device list changes infrequently, so longer TTL is appropriate.

        Returns:
            List of device dictionaries
        """
        with self._lock:
            # Check cache first
            if self._devices_cache and self._devices_cache.is_fresh():
                self._stats["devices_hits"] += 1
                result: list[dict[str, Any]] = self._devices_cache.data
                return result

            # Cache miss - fetch from API
            self._stats["devices_misses"] += 1

        # Release lock before API call
        try:
            data = self._spotify._get_devices_uncached()
        except Exception as e:
            self.logger.error(f"Failed to fetch devices from Spotify API: {e}")
            # Return stale cache if available
            if self._devices_cache:
                self.logger.warning("Returning stale devices cache due to API error")
                stale_result: list[dict[str, Any]] = self._devices_cache.data
                return stale_result
            return []

        # Update cache
        with self._lock:
            self._devices_cache = CacheEntry(
                data=data, timestamp=time.time(), ttl=self._devices_ttl
            )

        return data

    def get_audio_features(self, track_id: str) -> Optional[dict[str, Any]]:
        """
        Get audio features for a track with caching.

        Audio features are immutable per track, so they can be cached
        for a long time (5 minutes by default).

        Args:
            track_id: Spotify track ID

        Returns:
            Audio features dictionary or None on error
        """
        with self._lock:
            # Check cache first
            if track_id in self._features_cache:
                entry = self._features_cache[track_id]
                if entry.is_fresh():
                    self._stats["features_hits"] += 1
                    result: Optional[dict[str, Any]] = entry.data
                    return result

            # Cache miss - fetch from API
            self._stats["features_misses"] += 1

        # Release lock before API call
        try:
            data = self._spotify._get_audio_features_uncached(track_id)
        except Exception as e:
            self.logger.error(f"Failed to fetch audio features from Spotify API: {e}")
            # Return stale cache if available
            if track_id in self._features_cache:
                self.logger.warning(f"Returning stale features cache for track {track_id}")
                stale_result: Optional[dict[str, Any]] = self._features_cache[track_id].data
                return stale_result
            return None

        # Update cache
        with self._lock:
            self._features_cache[track_id] = CacheEntry(
                data=data, timestamp=time.time(), ttl=self._features_ttl
            )

        return data

    def invalidate_playback(self) -> None:
        """
        Invalidate playback cache.

        Useful when playback control commands are issued (play/pause/next/prev)
        to force fresh data on next request.
        """
        with self._lock:
            self._playback_cache = None
            self.logger.debug("Playback cache invalidated")

    def invalidate_devices(self) -> None:
        """Invalidate devices cache to force refresh on next request."""
        with self._lock:
            self._devices_cache = None
            self.logger.debug("Devices cache invalidated")

    def invalidate_all(self) -> None:
        """Clear all cached data."""
        with self._lock:
            self._playback_cache = None
            self._devices_cache = None
            self._features_cache.clear()
            self.logger.info("All caches invalidated")

    def get_stats(self) -> dict[str, Any]:
        """
        Get cache statistics for monitoring.

        Returns:
            Dictionary with cache hit/miss counts and rates
        """
        with self._lock:
            stats = self._stats.copy()

        # Calculate hit rates
        playback_total = stats["playback_hits"] + stats["playback_misses"]
        devices_total = stats["devices_hits"] + stats["devices_misses"]
        features_total = stats["features_hits"] + stats["features_misses"]

        # Create a new dict with proper types for hit rates
        result: dict[str, Any] = stats.copy()
        result["playback_hit_rate"] = (
            stats["playback_hits"] / playback_total if playback_total > 0 else 0.0
        )
        result["devices_hit_rate"] = (
            stats["devices_hits"] / devices_total if devices_total > 0 else 0.0
        )
        result["features_hit_rate"] = (
            stats["features_hits"] / features_total if features_total > 0 else 0.0
        )

        return result

    def reset_stats(self) -> None:
        """Reset cache statistics counters."""
        with self._lock:
            for key in self._stats:
                self._stats[key] = 0
            self.logger.info("Cache statistics reset")
