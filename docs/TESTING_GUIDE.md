# DJ Bones Testing Guide

## Quick Start Testing

### 1. Run All Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Run all tests with coverage
pytest

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/test_audio_sync.py -v
```

### 2. Test Audio Sync Module

```bash
# Test only audio sync functionality
pytest tests/test_audio_sync.py -v

# With coverage report
pytest tests/test_audio_sync.py --cov=src/dj_bones/audio --cov-report=html
```

### 3. Integration Testing (Hardware Required)

```bash
# Start the application
python -m dj_bones.main

# Look for these log messages:
# ✓ "Servo controller initialized"
# ✓ "Spotify client initialized"
# ✓ "Audio sync controller initialized"
# ✓ "Audio sync thread started"
# ✓ "DJ BONES IS READY!"
```

## Hardware Testing Procedure

### Prerequisites

1. Raspberry Pi with PCA9685 servo controller
2. Servo connected to channel 0 (or configured channel)
3. Adequate power supply for servo (5V, 2A+ recommended)
4. Spotify Premium account
5. Active Spotify device with music playing

### Step-by-Step Hardware Test

#### Phase 1: Servo Basic Movement

1. **Test Manual Servo Control**:
   ```python
   from dj_bones.servo.controller import ServoController
   from dj_bones.config.settings import Settings
   import time

   settings = Settings.load()
   servo = ServoController(settings)

   # Test closed position (90°)
   print("Testing closed position...")
   servo.set_angle(0, 90.0)
   time.sleep(2)

   # Test open position (120°)
   print("Testing open position...")
   servo.set_angle(0, 120.0)
   time.sleep(2)

   # Test smooth sweep
   print("Testing smooth sweep...")
   servo.sweep(0, 90.0, 120.0, duration=2.0)
   time.sleep(1)
   servo.sweep(0, 120.0, 90.0, duration=2.0)

   print("Servo test complete!")
   ```

2. **Expected Results**:
   - Servo should move smoothly between positions
   - No jerking or stuttering
   - Returns to expected position
   - No unusual sounds (grinding, buzzing beyond normal PWM)

#### Phase 2: Spotify Connection

1. **Test Spotify Authentication**:
   ```bash
   python -m dj_bones.main
   ```

2. **Expected Results**:
   - Shows authentication URL on first run
   - Successfully authenticates after following instructions
   - Lists available Spotify devices
   - Shows currently playing track (if any)

#### Phase 3: Audio Sync Testing

1. **Prepare Test Tracks**:
   - **Strong Beat Track**: "Uptown Funk" by Bruno Mars, "Billie Jean" by Michael Jackson
   - **Dynamic Track**: "Bohemian Rhapsody" by Queen
   - **Electronic Track**: "Sandstorm" by Darude

2. **Test Each Sync Mode**:

   **Combo Mode (Default)**:
   ```bash
   # In .env or environment:
   export JAW_SYNC_MODE="combo"
   python -m dj_bones.main
   ```
   - Play track with strong beats
   - Jaw should open on beats with intensity based on loudness
   - Should look "alive" and reactive

   **Beat Mode**:
   ```bash
   export JAW_SYNC_MODE="beat"
   python -m dj_bones.main
   ```
   - Play rhythmic track
   - Jaw should open precisely on beats
   - Consistent movement pattern

   **Loudness Mode**:
   ```bash
   export JAW_SYNC_MODE="loudness"
   python -m dj_bones.main
   ```
   - Play dynamic track
   - Jaw should open more during loud parts
   - Smooth, continuous motion

3. **Expected Results**:
   - Jaw movement synchronized to music
   - No jarring or erratic movements
   - Returns to closed position when paused
   - Smooth transitions between tracks

#### Phase 4: Latency Testing

1. **Check Synchronization**:
   - Play track with very strong, clear beats (e.g., "We Will Rock You")
   - Watch jaw movement vs. audible beat
   - Should be in sync (within ~50ms)

2. **Adjust if Needed**:
   ```bash
   # If jaw is behind beat
   export JAW_LATENCY_COMPENSATION_MS="200"

   # If jaw is ahead of beat
   export JAW_LATENCY_COMPENSATION_MS="100"
   ```

3. **Test Different Values**:
   - Try 50ms increments (100, 150, 200, 250)
   - Note optimal value for your setup
   - Save in .env file

#### Phase 5: Endurance Testing

1. **Long-Running Test**:
   ```bash
   python -m dj_bones.main
   ```
   - Play 5-10 songs continuously
   - Watch for memory leaks
   - Check for servo drift or overheating
   - Monitor CPU usage

2. **Track Changes**:
   - Skip between tracks rapidly
   - Verify smooth transitions
   - Check logs for errors

3. **Pause/Resume**:
   - Pause music
   - Verify jaw returns to closed
   - Resume music
   - Verify sync continues

## Mock Mode Testing (No Hardware)

For development on non-Raspberry Pi systems:

```bash
# Run on Mac/Linux/Windows
python -m dj_bones.main
```

- Will show: "ServoKit not available - running in mock mode"
- All servo movements logged instead of executed
- Perfect for testing logic without hardware

## Unit Test Coverage

Current test coverage (92% for audio sync module):

```
Name                           Stmts   Miss  Cover
--------------------------------------------------
src/dj_bones/audio/sync.py      201     16    92%
```

### Running with Coverage

```bash
# Generate coverage report
pytest --cov=src/dj_bones --cov-report=html

# Open in browser
open htmlcov/index.html  # Mac
xdg-open htmlcov/index.html  # Linux
```

## Troubleshooting Test Failures

### Servo Tests Failing

**Symptom**: ServoKit import errors
```
ImportError: No module named 'adafruit_servokit'
```

**Solution**:
- This is normal on non-Raspberry Pi systems
- Tests should mock ServoController
- On Raspberry Pi: `pip install adafruit-circuitpython-servokit`

### Spotify Tests Failing

**Symptom**: Authentication errors
```
ValueError: Spotify configuration errors
```

**Solution**:
- Set `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` in .env
- Run authentication flow once
- Token cached in `~/.cache/dj-bones/.spotify_cache`

### Audio Sync Tests Failing

**Symptom**: Timing-sensitive test failures

**Solution**:
- Tests use fixed time values
- Should be deterministic
- Check for system time issues
- Verify mock objects configured correctly

## Performance Testing

### CPU Usage Test

```bash
# Start application
python -m dj_bones.main &

# Monitor CPU (Linux)
top -p $(pgrep -f dj_bones)

# Monitor CPU (Mac)
top -pid $(pgrep -f dj_bones)
```

**Expected**: <10% CPU on Raspberry Pi 3+, <5% on Pi 4

### Memory Usage Test

```bash
# Monitor memory
watch -n 1 'ps aux | grep dj_bones | grep -v grep'
```

**Expected**: ~50-100MB resident memory, stable over time

### Network Usage Test

```bash
# Monitor Spotify API calls
tail -f dj_bones.log | grep -i spotify
```

**Expected**: ~2-3 calls per second (well within rate limits)

## Debugging Tips

### Enable Debug Logging

Edit `main.py`:
```python
setup_logging(level=logging.DEBUG)
```

### Check Audio Analysis Data

```python
from dj_bones.spotify.client import SpotifyClient
from dj_bones.config.settings import Settings

settings = Settings.load()
client = SpotifyClient(settings)

# Get currently playing track
playback = client.get_current_playback()
track_id = playback['item']['id']

# Get audio analysis
analysis = client.get_audio_analysis(track_id)

# Inspect beats
print(f"Beats: {len(analysis['beats'])}")
for beat in analysis['beats'][:5]:
    print(f"  Start: {beat['start']:.2f}s, Duration: {beat['duration']:.3f}s, Confidence: {beat['confidence']:.2f}")

# Inspect segments
print(f"\\nSegments: {len(analysis['segments'])}")
for segment in analysis['segments'][:5]:
    print(f"  Start: {segment['start']:.2f}s, Loudness: {segment['loudness_max']:.1f}dB")
```

### Test Servo Directly

```python
from adafruit_servokit import ServoKit
import time

# Direct hardware test (Raspberry Pi only)
kit = ServoKit(channels=16, address=0x40, frequency=50)

# Test channel 0
kit.servo[0].angle = 90  # Closed
time.sleep(1)
kit.servo[0].angle = 120  # Open
time.sleep(1)
kit.servo[0].angle = 90  # Closed
```

### Verify Audio Analysis Timing

```python
import time
from dj_bones.audio.sync import AudioSyncController
from dj_bones.spotify.client import SpotifyClient
from dj_bones.servo.controller import ServoController
from dj_bones.config.settings import Settings

settings = Settings.load()
spotify = SpotifyClient(settings)
servo = ServoController(settings)
sync = AudioSyncController(spotify, servo, settings)

# Get playback
playback = spotify.get_current_playback()
progress_ms = playback['progress_ms']
print(f"Progress: {progress_ms}ms ({progress_ms/1000:.2f}s)")

# Check what should be happening
if sync.audio_analysis:
    position_sec = progress_ms / 1000.0
    angle = sync._calculate_combo_angle(position_sec)
    print(f"Calculated angle: {angle:.1f}°")
```

## Continuous Integration

For automated testing in CI/CD:

```yaml
# .github/workflows/test.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: '3.12'
      - name: Install dependencies
        run: |
          pip install -e ".[dev]"
      - name: Run tests
        run: |
          pytest --cov=src/dj_bones --cov-report=xml
      - name: Upload coverage
        uses: codecov/codecov-action@v2
```

## Test Checklist

Before deploying to production:

- [ ] All unit tests pass (pytest)
- [ ] Audio sync tests pass (test_audio_sync.py)
- [ ] Manual servo test passes (Phase 1)
- [ ] Spotify authentication works (Phase 2)
- [ ] Audio sync works with real music (Phase 3)
- [ ] Latency tuned for your setup (Phase 4)
- [ ] Endurance test (30+ minutes) passes (Phase 5)
- [ ] CPU usage acceptable (<10%)
- [ ] Memory usage stable (no leaks)
- [ ] Network usage within limits
- [ ] Graceful shutdown works (Ctrl+C)
- [ ] Web interface accessible (http://localhost:8080)

## Getting Help

If tests fail or behavior is unexpected:

1. Check logs in `dj_bones.log`
2. Enable debug logging
3. Run hardware tests in phases
4. Verify configuration in .env
5. Check [AUDIO_SYNC.md](AUDIO_SYNC.md) for tuning tips
6. Review [GitHub Issues](https://github.com/yourusername/dj-bones/issues)

## Contributing Tests

When adding new features:

1. Write unit tests first (TDD)
2. Aim for >90% coverage
3. Include mock mode tests
4. Add integration tests for hardware
5. Update this guide with new test procedures
6. Document expected behavior

Good test characteristics:
- Fast execution (<1s per test)
- Deterministic (no random failures)
- Isolated (don't depend on other tests)
- Clear assertions (obvious what passed/failed)
- Good names (describe what they test)
