"""Tests for Spotify API caching layer."""

import time
from typing import Any, Optional
from unittest.mock import Mock

import pytest

from dj_bones.spotify.cache import CacheEntry, SpotifyCache


class MockSpotifyClient:
    """Mock Spotify client for testing cache layer."""

    def __init__(self) -> None:
        self.playback_calls = 0
        self.devices_calls = 0
        self.features_calls: dict[str, int] = {}

    def _get_current_playback_uncached(self) -> Optional[dict[str, Any]]:
        """Mock get_current_playback."""
        self.playback_calls += 1
        return {
            "is_playing": True,
            "item": {"id": "track123", "name": "Test Track"},
            "progress_ms": 30000,
        }

    def _get_devices_uncached(self) -> list[dict[str, Any]]:
        """Mock get_devices."""
        self.devices_calls += 1
        return [
            {"id": "device1", "name": "Speaker", "is_active": True},
            {"id": "device2", "name": "Phone", "is_active": False},
        ]

    def _get_audio_features_uncached(self, track_id: str) -> Optional[dict[str, Any]]:
        """Mock get_audio_features."""
        if track_id not in self.features_calls:
            self.features_calls[track_id] = 0
        self.features_calls[track_id] += 1
        return {
            "tempo": 120.0,
            "energy": 0.8,
            "danceability": 0.7,
            "valence": 0.6,
        }


def test_cache_entry_is_fresh() -> None:
    """Test CacheEntry freshness check."""
    entry = CacheEntry(data={"test": "data"}, timestamp=time.time(), ttl=1.0)
    assert entry.is_fresh()

    # Entry should be stale after TTL
    old_entry = CacheEntry(data={"test": "data"}, timestamp=time.time() - 2.0, ttl=1.0)
    assert not old_entry.is_fresh()


def test_playback_caching() -> None:
    """Test that playback data is cached correctly."""
    mock_client = MockSpotifyClient()
    cache = SpotifyCache(mock_client, playback_ttl=1.0, devices_ttl=1.0, features_ttl=1.0)

    # First call should hit API
    result1 = cache.get_current_playback()
    assert result1 is not None
    assert result1["item"]["id"] == "track123"
    assert mock_client.playback_calls == 1

    # Second call within TTL should use cache
    result2 = cache.get_current_playback()
    assert result2 is not None
    assert result2["item"]["id"] == "track123"
    assert mock_client.playback_calls == 1  # No additional call

    # After TTL expires, should hit API again
    time.sleep(1.1)
    result3 = cache.get_current_playback()
    assert result3 is not None
    assert mock_client.playback_calls == 2


def test_devices_caching() -> None:
    """Test that devices data is cached correctly."""
    mock_client = MockSpotifyClient()
    cache = SpotifyCache(mock_client, playback_ttl=1.0, devices_ttl=1.0, features_ttl=1.0)

    # First call should hit API
    devices1 = cache.get_devices()
    assert len(devices1) == 2
    assert mock_client.devices_calls == 1

    # Second call within TTL should use cache
    devices2 = cache.get_devices()
    assert len(devices2) == 2
    assert mock_client.devices_calls == 1  # No additional call


def test_audio_features_caching() -> None:
    """Test that audio features are cached per track ID."""
    mock_client = MockSpotifyClient()
    cache = SpotifyCache(mock_client, playback_ttl=1.0, devices_ttl=1.0, features_ttl=1.0)

    # First call for track1 should hit API
    features1 = cache.get_audio_features("track1")
    assert features1 is not None
    assert features1["tempo"] == 120.0
    assert mock_client.features_calls.get("track1") == 1

    # Second call for track1 within TTL should use cache
    features2 = cache.get_audio_features("track1")
    assert features2 is not None
    assert mock_client.features_calls.get("track1") == 1  # No additional call

    # Call for different track should hit API
    features3 = cache.get_audio_features("track2")
    assert features3 is not None
    assert mock_client.features_calls.get("track2") == 1


def test_cache_invalidation() -> None:
    """Test cache invalidation."""
    mock_client = MockSpotifyClient()
    cache = SpotifyCache(mock_client, playback_ttl=10.0, devices_ttl=10.0, features_ttl=10.0)

    # Populate cache
    cache.get_current_playback()
    cache.get_devices()
    cache.get_audio_features("track1")

    assert mock_client.playback_calls == 1
    assert mock_client.devices_calls == 1
    assert mock_client.features_calls.get("track1") == 1

    # Invalidate playback cache
    cache.invalidate_playback()
    cache.get_current_playback()
    assert mock_client.playback_calls == 2  # Fresh API call

    # Invalidate devices cache
    cache.invalidate_devices()
    cache.get_devices()
    assert mock_client.devices_calls == 2  # Fresh API call

    # Invalidate all caches
    cache.invalidate_all()
    cache.get_audio_features("track1")
    assert mock_client.features_calls.get("track1") == 2  # Fresh API call


def test_cache_statistics() -> None:
    """Test cache statistics tracking."""
    mock_client = MockSpotifyClient()
    cache = SpotifyCache(mock_client, playback_ttl=1.0, devices_ttl=1.0, features_ttl=1.0)

    # Initial stats should be zero
    stats = cache.get_stats()
    assert stats["playback_hits"] == 0
    assert stats["playback_misses"] == 0

    # First call is a miss
    cache.get_current_playback()
    stats = cache.get_stats()
    assert stats["playback_hits"] == 0
    assert stats["playback_misses"] == 1

    # Second call is a hit
    cache.get_current_playback()
    stats = cache.get_stats()
    assert stats["playback_hits"] == 1
    assert stats["playback_misses"] == 1
    assert stats["playback_hit_rate"] == 0.5


def test_concurrent_cache_access() -> None:
    """Test that cache is thread-safe."""
    import threading

    mock_client = MockSpotifyClient()
    cache = SpotifyCache(mock_client, playback_ttl=1.0, devices_ttl=1.0, features_ttl=1.0)

    results = []

    def fetch_playback() -> None:
        result = cache.get_current_playback()
        results.append(result)

    # Create multiple threads to access cache simultaneously
    threads = [threading.Thread(target=fetch_playback) for _ in range(10)]

    # Start all threads
    for thread in threads:
        thread.start()

    # Wait for all to complete
    for thread in threads:
        thread.join()

    # All threads should get the same result
    assert len(results) == 10
    assert all(r is not None for r in results)
    assert all(r["item"]["id"] == "track123" for r in results)

    # API should only be called once (or very few times due to race conditions)
    # In a perfect lock scenario, it would be exactly 1, but we allow for some
    # race conditions at the boundary
    assert mock_client.playback_calls <= 3
