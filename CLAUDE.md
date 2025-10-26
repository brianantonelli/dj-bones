# Claude Context: DJ Bones Project

> AI assistant guide for understanding and working with the DJ Bones codebase

## Project Overview

DJ Bones is a Raspberry Pi-powered animatronic Halloween skeleton that synchronizes jaw movements with Spotify music playback. The system uses:
- **Real-time audio analysis** for beat detection and energy mapping
- **Neural TTS** with spooky audio effects for announcements
- **Multi-threaded architecture** for concurrent servo control, API polling, and web serving
- **Thread-safe state management** for cross-component communication

**Primary Language:** Python 3.12+ with strict typing (`mypy --strict`)

**Key Technologies:**
- `spotipy` - Spotify Web API client
- `adafruit-circuitpython-pca9685` - Servo control via I2C
- `FastAPI` + `uvicorn` - Web server
- `piper-tts` - Neural text-to-speech
- `pygame` - Audio playback
- `numpy` + `scipy` - Audio signal processing

## Architecture

### Thread Model

The application runs **four concurrent threads**:

1. **Main Thread** (`main.py:main`)
   - Keeps application alive with infinite sleep loop
   - Coordinates startup and shutdown
   - Handles signal handlers (SIGINT, SIGTERM)

2. **Web Server Thread** (`main.py:start_web_server`)
   - Runs FastAPI + Uvicorn on port 8080
   - Serves REST API and static files
   - Does NOT directly control hardware - uses shared state

3. **State Update Thread** (`main.py:update_state_loop`)
   - Polls Spotify API every 2 seconds
   - Updates shared state with playback info
   - Triggers announcements on track changes
   - Updates Bluetooth status every 5 seconds

4. **Audio Sync Thread** (`main.py:audio_sync_loop`)
   - Runs at 30Hz (configurable)
   - Updates jaw servo based on BPM and audio energy
   - Uses time interpolation between API calls for smooth motion

### State Management Pattern

**Critical:** All inter-thread communication goes through `state.py:ApplicationState`

```python
# Get the singleton state instance
from dj_bones.state import get_state
state = get_state()

# Update state (thread-safe with RLock)
state.update_playback(is_playing=True, track_name="Example", artist="Artist")

# Read state snapshot (also thread-safe)
snapshot = state.get_snapshot()
```

**Never** pass objects directly between threads. Always use the state manager.

### Dependency Injection Pattern

Core components are instantiated in `main.py` and injected into the web server:

```python
# In main.py
spotify_client = SpotifyClient(settings)
servo_controller = ServoController(settings)

# Register with web server for API access
from dj_bones.web.server import set_spotify_client, set_settings
set_spotify_client(spotify_client)
set_settings(settings)
```

This allows the web server to access components without creating its own instances.

## Key Components

### 1. Settings System (`config/settings.py`)

Uses Pydantic-style dataclasses with environment variable loading:

```python
@dataclass
class SpotifyConfig:
    client_id: str  # Required, no default
    client_secret: str
    redirect_uri: str = "http://127.0.0.1:8888/callback"  # Optional with default

settings = Settings.load()  # Loads from env vars
settings.spotify.client_id  # Access nested config
```

**Important:** Settings include persistent runtime state (jaw angles, etc.) saved to `~/.cache/dj-bones/settings.json`

### 2. Spotify Client (`spotify/client.py`)

**Caching Layer:** Uses `spotify/cache.py` to avoid rate limits:
- Playback data: 2s TTL
- Devices: 10s TTL
- Audio features: 300s TTL (per track)

**Pattern:**
```python
# Always check cache first, then API
playback = spotify.get_current_playback()  # Cached automatically
features = spotify.get_audio_features(track_id)  # Cached per track
```

### 3. Servo Controller (`servo/controller.py`)

**Auto-mock on non-Pi systems:**
```python
# Automatically detects platform
servo = ServoController(settings)
servo.set_angle(0, 90)  # Real hardware on Pi, logs on other systems
```

**Hardware:** Controls PCA9685 via I2C (address 0x40, frequency 50Hz)

### 4. Audio Sync (`audio/sync.py`)

Three sync modes:
- `beat` - Opens jaw on beat (BPM-based calculation)
- `loudness` - Proportional to audio energy (0-1)
- `combo` - Beat timing + energy modulation (recommended)

**Pattern:**
```python
# Called at 30Hz in audio sync thread
audio_sync.update()  # Checks playback, updates jaw position
```

Uses **latency compensation** to account for network delays (default 150ms).

### 5. TTS System (`tts/`)

Components:
- `piper_client.py` - Neural TTS with `piper` executable
- `audio_effects.py` - Real-time DSP (pitch shift, reverb, distortion)
- `audio_analyzer.py` - RMS amplitude analysis for jaw sync
- `speech_controller.py` - Orchestrates TTS + jaw animation

**Pattern:**
```python
speech = SpeechController(piper_client, servo_controller, settings)
speech.speak("Hello mortals")  # Blocks until complete, syncs jaw
```

### 6. Announcer (`announcer.py`)

Automatic spooky announcements on track changes:
- Checks track ID changes
- Enforces cooldown (default 10s)
- Randomizes phrases from templates
- Cleans track names (removes "Remastered", "feat.", etc.)

**Pattern:**
```python
# Called by state update thread on each Spotify poll
announcer.check_and_announce(
    track_id=track_id,
    track_name=track_name,
    artist=artist,
    is_startup=False  # True only on first check
)
```

### 7. Web Server (`web/server.py`)

FastAPI with:
- Static file serving (`/` → `index.html`)
- REST API (`/api/*`)
- WebSocket for future live updates
- CORS enabled for development

**Global state pattern:**
```python
# Components registered at startup
_spotify_client: Optional[SpotifyClient] = None
_settings: Optional[Settings] = None

def set_spotify_client(client: SpotifyClient) -> None:
    global _spotify_client
    _spotify_client = client

# Used in endpoints
@app.get("/api/playback")
async def get_playback() -> dict[str, Any]:
    if not _spotify_client:
        raise HTTPException(503, "Spotify not initialized")
    return _spotify_client.get_current_playback()
```

## Common Tasks

### Adding a New Configuration Option

1. Add to appropriate config class in `config/settings.py`:
   ```python
   @dataclass
   class JawConfig:
       new_option: float = 1.0  # Add with default
   ```

2. Update `.env.example`:
   ```bash
   export NEW_OPTION="1.0"
   ```

3. Add environment variable loading in `Settings.load()` if needed

4. Update tests in `tests/test_config.py`

### Adding a New API Endpoint

1. Add endpoint to `web/server.py`:
   ```python
   @app.get("/api/new-endpoint")
   async def new_endpoint() -> dict[str, Any]:
       # Use injected components via globals
       if not _spotify_client:
           raise HTTPException(503, "Not initialized")
       return {"data": "value"}
   ```

2. Update frontend in `web/static/app.js` if needed

3. Add to API documentation in `README.md`

### Adding a New Sync Mode

1. Add enum to `audio/sync.py`:
   ```python
   class SyncMode(Enum):
       NEW_MODE = "new_mode"
   ```

2. Implement calculation method:
   ```python
   def _calculate_new_mode_angle(self, position_sec: float) -> float:
       # Calculate target angle based on position
       return target_angle
   ```

3. Add case to `_update_jaw_position()`:
   ```python
   elif self.sync_mode == SyncMode.NEW_MODE:
       target_angle = self._calculate_new_mode_angle(position_sec)
   ```

4. Update settings and documentation

### Adding Tests

Tests use `pytest` with these fixtures (see `tests/conftest.py`):
- `mock_settings` - Settings with test values
- `temp_cache_dir` - Temporary cache directory

**Pattern:**
```python
def test_new_feature(mock_settings: Settings) -> None:
    """Test description following Google style."""
    # Arrange
    component = Component(mock_settings)

    # Act
    result = component.method()

    # Assert
    assert result == expected
```

**Run tests:**
```bash
make test              # With coverage
uv run pytest -v       # Verbose
uv run pytest -k test_name  # Single test
```

## Design Patterns & Conventions

### Code Style

- **Type hints everywhere:** All functions have return types and parameter types
- **Strict mypy:** Code must pass `mypy --strict` (no `Any` without justification)
- **Docstrings:** Google style for all public functions/classes
- **Line length:** 100 characters (enforced by ruff)

### Error Handling

**Pattern:** Try-catch-log-continue (don't crash threads)

```python
def update_loop() -> None:
    while True:
        try:
            # Do work
            pass
        except Exception as e:
            logger.error(f"Error in loop: {e}", exc_info=True)
            # Don't raise - keep thread alive
        time.sleep(interval)
```

### Logging

Use module-level loggers:
```python
logger = logging.getLogger(__name__)
logger.info("Starting component")
logger.warning("Non-fatal issue")
logger.error("Error occurred", exc_info=True)  # Include traceback
```

Log levels:
- `DEBUG` - Verbose state updates (servo positions, etc.)
- `INFO` - Important events (track changes, startup)
- `WARNING` - Recoverable issues (API failures with fallback)
- `ERROR` - Serious problems (with exc_info=True)

### Mock Hardware Pattern

Check for Pi-specific modules:
```python
try:
    import board
    import busio
    from adafruit_pca9685 import PCA9685
    MOCK_MODE = False
except (ImportError, NotImplementedError):
    MOCK_MODE = True

if MOCK_MODE:
    logger.warning("Running in MOCK mode (no hardware)")
```

This allows development on non-Pi systems.

## File Organization

```
src/dj_bones/
├── __init__.py              # Empty, marks as package
├── main.py                  # Entry point, thread coordination
├── state.py                 # Thread-safe shared state (CRITICAL)
├── announcer.py             # Track change announcements
├── audio/
│   ├── __init__.py
│   └── sync.py              # Music-reactive servo control
├── bluetooth/
│   ├── __init__.py
│   └── manager.py           # Bluetooth device management
├── config/
│   ├── __init__.py
│   ├── settings.py          # Configuration dataclasses
│   └── persistence.py       # Save/load runtime settings
├── servo/
│   ├── __init__.py
│   └── controller.py        # PCA9685 servo control
├── spotify/
│   ├── __init__.py
│   ├── client.py            # Spotify API wrapper
│   └── cache.py             # API response caching
├── tts/
│   ├── __init__.py
│   ├── piper_client.py      # Piper TTS interface
│   ├── audio_effects.py     # DSP effects (pitch, reverb)
│   ├── audio_analyzer.py    # RMS amplitude analysis
│   └── speech_controller.py # TTS orchestration + jaw sync
└── web/
    ├── __init__.py
    ├── server.py            # FastAPI application
    └── static/              # HTML/CSS/JS frontend
        ├── index.html
        ├── styles.css
        └── app.js
```

## Testing Strategy

### Unit Tests
- Mock external dependencies (Spotify API, hardware)
- Test individual components in isolation
- Use fixtures for common setup

### Integration Tests
- Test component interactions
- Use real Settings but mock I/O

### Manual Testing
Run on actual hardware:
```bash
# On Raspberry Pi
make deploy_pi      # Deploy and restart service
make logs_pi        # Watch logs
make ssh_pi         # SSH to Pi
```

## Deployment

### Development
```bash
uv run dj-bones     # Run locally
make run            # Same as above
```

### Production (Raspberry Pi)
```bash
make deploy_pi      # Sync code, install deps, restart service
```

Service runs via systemd:
- **Service file:** `deployment/dj-bones.service`
- **Service name:** `dj-bones`
- **User:** `dino` (update for your system)
- **Logs:** `journalctl -u dj-bones -f`

## Important Gotchas

### 1. Thread Safety
**Always use `state.py` for inter-thread communication.** Don't pass objects directly between threads or you'll get race conditions.

### 2. Spotify Caching
The caching layer in `spotify/cache.py` is critical. Without it, the 30Hz audio sync thread would hammer the API with rate limit errors.

### 3. Mock Mode
The servo controller and TTS system both use mock mode on non-Pi systems. Don't assume hardware is available - check logs for "MOCK mode" warnings.

### 4. Settings Persistence
Runtime settings (jaw angles, etc.) are saved to `~/.cache/dj-bones/settings.json` and loaded on startup. Don't forget to call `settings.save_current_settings()` after changes.

### 5. Signal Handlers
The application uses signal handlers for graceful shutdown. Always update the signal handler in `main.py` if you add cleanup code.

### 6. Latency Compensation
Audio sync uses latency compensation (default 150ms) to account for network/processing delays. This is critical for beat sync accuracy.

### 7. Audio Analysis vs. Audio Features
- **Audio Features** (tempo, energy) come from Spotify API (cached 5min)
- **Audio Analysis** (beats, segments) would require real-time processing - not currently used

### 8. Bluetooth Dependency
Bluetooth manager requires `bluetoothctl` available on the system. It gracefully degrades if unavailable.

## Performance Considerations

- **Audio sync runs at 30Hz** - Keep `_update_jaw_position()` lightweight
- **State updates at 2 seconds** - Spotify playback polling interval
- **Caching is critical** - Don't bypass the cache layer
- **Servo movements are rate-limited** - Minimum 50ms between movements to prevent jitter

## Security Notes

- **Spotify credentials** are sensitive - never commit `.env` file
- **Cache files** contain access tokens - stored in `~/.cache/dj-bones/`
- **Web server** runs on all interfaces (0.0.0.0) - consider firewall on Pi

## Future Development

When working on new features, consider:

1. **Multi-servo choreography** - Extend `AudioSyncController` for multiple servos
2. **Web-based calibration** - Add UI for setting jaw angles without editing config
3. **Microphone input** - React to ambient sound instead of Spotify
4. **Movement patterns** - Pre-programmed choreography sequences
5. **LED integration** - Sync LED strips with music

## Questions to Ask When Modifying Code

- Does this need thread safety? → Use `state.py`
- Does this call an external API? → Add caching
- Does this control hardware? → Add mock mode
- Does this need configuration? → Add to `settings.py`
- Does this have side effects? → Add logging
- Can this fail? → Add try-catch with graceful degradation
- Is this user-facing? → Update `README.md`

## Useful Commands

```bash
# Development
make dev           # Run all checks (format, lint, type, test)
make test          # Run tests with coverage
make run           # Run application locally

# Deployment
make deploy_pi     # Full deployment to Pi
make deploy_ui     # Quick UI-only deployment
make logs_pi       # View Pi logs
make ssh_pi        # SSH to Pi

# Code Quality
uv run mypy src/dj_bones          # Type checking
uv run ruff check src tests       # Linting
uv run ruff format src tests      # Formatting
uv run pytest --cov               # Test coverage
```

## Contact & Resources

- **Author:** Brian Antonelli
- **License:** MIT
- **Python Version:** 3.12+
- **Hardware:** Raspberry Pi 3/4/5, PCA9685, MG996R servo

**External Documentation:**
- [Spotify Web API](https://developer.spotify.com/documentation/web-api)
- [PCA9685 Guide](https://learn.adafruit.com/16-channel-pwm-servo-driver)
- [Piper TTS](https://github.com/rhasspy/piper)

---

**Last Updated:** 2025-01-26

This document should be updated when major architectural changes occur.
