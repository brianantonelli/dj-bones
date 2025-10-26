# Spotify API Caching Implementation

## Overview

This document describes the centralized caching layer implemented to solve Spotify API rate limiting issues in DJ Bones.

## Problem Statement

The application was experiencing Spotify API rate limiting (HTTP 429 errors) due to multiple components calling the API simultaneously:

1. **State Update Loop** (every 2s): Calls `get_current_playback()` and `get_devices()`
2. **Audio Sync Loop** (every ~33ms): Calls `get_current_playback()`
3. **Web UI Endpoints**: Calls `get_current_playback()`, `get_devices()`, and `get_audio_features()`

Without caching, these overlapping requests caused excessive API usage and triggered rate limits.

## Solution: Centralized Caching Layer

### Architecture

The caching layer consists of:

1. **`SpotifyCache` class** (`src/dj_bones/spotify/cache.py`)
   - Thread-safe caching with TTL-based expiration
   - Per-endpoint cache management
   - Cache statistics tracking

2. **SpotifyClient integration** (`src/dj_bones/spotify/client.py`)
   - All public API methods now use cache by default
   - Uncached methods prefixed with `_` for internal use
   - Automatic cache invalidation on playback control operations

3. **Configuration** (`src/dj_bones/config/settings.py`)
   - Configurable TTL values per cache type
   - Environment variable support

### Cache TTL Values

The following TTL (Time To Live) values are used by default:

| Cache Type | Default TTL | Reasoning |
|------------|-------------|-----------|
| Playback | 2.0 seconds | Playback state changes frequently (track changes, progress updates) |
| Devices | 10.0 seconds | Device list changes infrequently (users don't often switch devices) |
| Audio Features | 300.0 seconds (5 min) | Audio features are immutable per track, safe to cache long-term |

### Thread Safety

The cache uses a `threading.Lock` to ensure thread-safe access:

- Lock is acquired only for cache lookups and updates
- Lock is released before making API calls (to avoid blocking other threads)
- Double-checked locking pattern prevents race conditions

### Cache Invalidation

Cache is automatically invalidated when playback state changes:

- `play()` - Invalidates playback cache
- `pause()` - Invalidates playback cache
- `next_track()` - Invalidates playback cache
- `previous_track()` - Invalidates playback cache

Manual invalidation is also available via:

- `spotify_client.invalidate_cache()` - Invalidate all caches
- API endpoint: `POST /api/cache/invalidate`

### Stale Cache Fallback

If an API call fails and stale cache data is available, the cache will return the stale data with a warning log. This provides graceful degradation during network issues.

## Usage

### Basic Usage

All existing code continues to work without changes:

```python
# This now uses caching automatically
playback = spotify_client.get_current_playback()
devices = spotify_client.get_devices()
features = spotify_client.get_audio_features(track_id)
```

### Monitoring Cache Performance

Get cache statistics:

```python
stats = spotify_client.get_cache_stats()
print(f"Playback hit rate: {stats['playback_hit_rate']:.2%}")
```

Via API:

```bash
curl http://localhost:8080/api/cache/stats
```

Response:

```json
{
  "status": "success",
  "cache_stats": {
    "playback_hits": 150,
    "playback_misses": 10,
    "playback_hit_rate": 0.9375,
    "devices_hits": 20,
    "devices_misses": 2,
    "devices_hit_rate": 0.9091,
    "features_hits": 5,
    "features_misses": 1,
    "features_hit_rate": 0.8333
  }
}
```

### Configuration

Customize cache TTL values via environment variables:

```bash
# .env file
SPOTIFY_CACHE_PLAYBACK_TTL=2.0    # seconds
SPOTIFY_CACHE_DEVICES_TTL=10.0    # seconds
SPOTIFY_CACHE_FEATURES_TTL=300.0  # seconds (5 minutes)
```

Or programmatically:

```python
settings = Settings.load()
settings.spotify.cache_playback_ttl = 1.0  # More aggressive caching
```

## Performance Impact

### Expected Cache Hit Rates

Based on the application's usage patterns:

- **Playback Cache**: ~95% hit rate
  - Audio sync loop runs at 30Hz but checks API every 0.5s
  - State update loop runs at 0.5Hz (every 2s)
  - Web UI polls occasionally
  - Most requests served from cache

- **Devices Cache**: ~90% hit rate
  - Checked every 2s by state update loop
  - Web UI requests occasionally
  - Device list rarely changes

- **Audio Features Cache**: ~99% hit rate
  - Fetched once per track change
  - Subsequent requests served from cache
  - Very high hit rate due to long TTL

### API Request Reduction

**Before Caching:**
- State update loop: 0.5 req/s × 2 endpoints = 1 req/s
- Audio sync loop: 2 req/s (every 0.5s)
- Web UI: ~1 req/s
- **Total: ~4 req/s**

**After Caching:**
- State update loop: 0.5 req/s (cached within own interval)
- Audio sync loop: 0.5 req/s (shares cache with state loop)
- Web UI: ~0 req/s (uses cache)
- **Total: ~0.5 req/s (87.5% reduction)**

## Testing

Comprehensive tests are provided in `tests/test_spotify_cache.py`:

```bash
pytest tests/test_spotify_cache.py -v
```

Tests cover:
- Cache entry freshness
- Playback caching behavior
- Devices caching behavior
- Audio features caching per track
- Cache invalidation
- Statistics tracking
- Thread safety

## Tuning Guidelines

### Adjust TTL Values Based On:

1. **Rate Limit Errors**
   - If you see 429 errors: Increase TTL values
   - Start by doubling the current values

2. **Responsiveness Requirements**
   - If playback control feels laggy: Decrease playback TTL
   - Minimum recommended: 1.0 second

3. **Network Reliability**
   - Poor network: Increase TTL to reduce API dependency
   - Reliable network: Use shorter TTL for fresher data

### Monitoring

Watch logs for these indicators:

```
SpotifyCache initialized: playback_ttl=2.0s, devices_ttl=10.0s, features_ttl=300.0s
```

Check cache stats periodically:

```python
# Log cache stats every 60 seconds
stats = spotify_client.get_cache_stats()
logger.info(f"Cache hit rates: playback={stats['playback_hit_rate']:.2%}, "
           f"devices={stats['devices_hit_rate']:.2%}, "
           f"features={stats['features_hit_rate']:.2%}")
```

## Files Modified

- **Created**: `src/dj_bones/spotify/cache.py` - Caching implementation
- **Modified**: `src/dj_bones/spotify/client.py` - Integrated cache layer
- **Modified**: `src/dj_bones/config/settings.py` - Added cache configuration
- **Modified**: `src/dj_bones/audio/sync.py` - Updated comments (no functional change)
- **Modified**: `src/dj_bones/web/server.py` - Added cache stats endpoints
- **Created**: `tests/test_spotify_cache.py` - Comprehensive cache tests
- **Created**: `CACHE_IMPLEMENTATION.md` - This documentation

## Migration Notes

No code changes required in consuming code. The caching layer is transparent:

- All existing `spotify_client.get_*()` calls now use caching
- Behavior is identical, just faster with fewer API calls
- Cache is automatically initialized when `SpotifyClient` is created

## Troubleshooting

### Still Seeing Rate Limits

1. Check cache hit rates - should be >85%
2. Increase TTL values in configuration
3. Verify cache is being initialized (check logs)
4. Check for code calling `_uncached` methods directly (shouldn't happen)

### Stale Data Issues

1. Decrease TTL values for affected endpoint
2. Use `invalidate_cache()` after state-changing operations
3. Check if playback control operations properly invalidate cache

### Performance Issues

1. Monitor cache statistics regularly
2. Adjust TTL values based on access patterns
3. Consider increasing TTL for rarely-changing data (devices, features)

## Future Enhancements

Possible improvements:

1. **Smart invalidation**: Invalidate cache based on track change detection
2. **Predictive pre-fetching**: Pre-fetch next track's audio features
3. **Adaptive TTL**: Automatically adjust TTL based on rate limit responses
4. **Distributed caching**: Share cache across multiple instances (Redis)
5. **Cache warming**: Pre-populate cache on startup

## References

- Spotify Web API Rate Limits: https://developer.spotify.com/documentation/web-api/concepts/rate-limits
- Spotify API Best Practices: https://developer.spotify.com/documentation/web-api/concepts/api-calls
