# BPM-Based Beat Synchronization Algorithm Reference

## Quick Reference

### Core Algorithm

```python
# Given:
tempo_bpm = 120.0           # From Spotify audio features
energy = 0.8                # From Spotify audio features
position_sec = 5.234        # Current track position

# Calculate beat interval
beat_interval = 60.0 / tempo_bpm  # 0.5 seconds per beat at 120 BPM

# Calculate position within beat cycle
position_in_beat = (position_sec % beat_interval) / beat_interval
# Result: 0.0 = start of beat, 0.5 = halfway through beat, 1.0 = next beat

# Determine if jaw should be open (first 40% of beat)
is_on_beat = position_in_beat < 0.4
```

## Three Sync Modes

### 1. Beat Mode - Pure Rhythm

**Purpose**: Simple beat-synchronized movement without energy modulation

**Algorithm**:
```python
def calculate_beat_angle(position_sec, tempo_bpm, closed_angle, open_angle):
    beat_interval = 60.0 / tempo_bpm
    position_in_beat = (position_sec % beat_interval) / beat_interval

    if position_in_beat < 0.4:
        # Quick open, slow close
        timing_factor = 1.0 - (position_in_beat / 0.4)
        angle_range = open_angle - closed_angle
        return closed_angle + (angle_range * timing_factor)

    return closed_angle
```

**Characteristics**:
- Opens jaw on every beat
- Same intensity for all beats
- Predictable, mechanical movement
- Good for steady visual rhythm

**Example** (120 BPM, 0.5s beat interval):
```
Time (s)  | Position in Beat | Timing Factor | Jaw State
----------|------------------|---------------|----------
0.00      | 0.00 (0%)       | 1.00          | Fully Open
0.05      | 0.10 (10%)      | 0.75          | 75% Open
0.10      | 0.20 (20%)      | 0.50          | 50% Open
0.15      | 0.30 (30%)      | 0.25          | 25% Open
0.20      | 0.40 (40%)      | 0.00          | Closed
0.25      | 0.50 (50%)      | -             | Closed
0.50      | 0.00 (0%)       | 1.00          | Fully Open (next beat)
```

### 2. Energy Mode - Constant Expression

**Purpose**: Hold jaw open proportional to track's energy level

**Algorithm**:
```python
def calculate_energy_angle(energy, closed_angle, open_angle):
    energy_factor = max(0.0, min(1.0, energy))
    angle_range = open_angle - closed_angle
    return closed_angle + (angle_range * energy_factor)
```

**Characteristics**:
- Constant opening throughout track
- Higher energy = more open jaw
- No beat synchronization
- Good for sustained expression

**Example**:
```
Energy | Angle (90-120 range)
-------|---------------------
0.0    | 90° (closed)
0.25   | 97.5°
0.50   | 105°
0.75   | 112.5°
1.0    | 120° (fully open)
```

### 3. Combo Mode - Rhythm + Expression (RECOMMENDED)

**Purpose**: Beat timing with energy-based intensity modulation

**Algorithm**:
```python
def calculate_combo_angle(position_sec, tempo_bpm, energy, closed_angle, open_angle):
    beat_interval = 60.0 / tempo_bpm
    position_in_beat = (position_sec % beat_interval) / beat_interval

    # Only open during first 40% of beat
    if position_in_beat > 0.4:
        return closed_angle

    # Calculate timing factor
    timing_factor = 1.0 - (position_in_beat / 0.4)

    # Modulate by energy (minimum 30% for visibility)
    energy_factor = max(0.3, min(1.0, energy))

    # Combine factors
    combined_factor = timing_factor * energy_factor
    angle_range = open_angle - closed_angle
    return closed_angle + (angle_range * combined_factor)
```

**Characteristics**:
- Beat timing from BPM
- Intensity from energy level
- Minimum 30% opening ensures movement
- Best balance of rhythm and expression

**Example** (120 BPM, energy=0.8):
```
Time (s)  | Pos in Beat | Timing | Energy | Combined | Jaw Angle
----------|-------------|--------|--------|----------|----------
0.00      | 0.00 (0%)   | 1.00   | 0.80   | 0.80     | 114° (80% open)
0.05      | 0.10 (10%)  | 0.75   | 0.80   | 0.60     | 108° (60% open)
0.10      | 0.20 (20%)  | 0.50   | 0.80   | 0.40     | 102° (40% open)
0.15      | 0.30 (30%)  | 0.25   | 0.80   | 0.20     | 96° (20% open)
0.20      | 0.40 (40%)  | 0.00   | -      | -        | 90° (closed)
0.25      | 0.50 (50%)  | -      | -      | -        | 90° (closed)
0.50      | 0.00 (0%)   | 1.00   | 0.80   | 0.80     | 114° (next beat)
```

## Mathematical Details

### Beat Interval Calculation

```python
# Tempo in BPM (beats per minute)
tempo_bpm = 120.0

# Convert to seconds per beat
beat_interval = 60.0 / tempo_bpm
# Result: 0.5 seconds per beat

# Common tempos:
# 60 BPM  -> 1.0 second per beat
# 90 BPM  -> 0.667 seconds per beat
# 120 BPM -> 0.5 seconds per beat
# 140 BPM -> 0.429 seconds per beat
# 180 BPM -> 0.333 seconds per beat
```

### Position in Beat Cycle

```python
# Current position in track
position_sec = 5.234

# Calculate which beat we're on
beat_number = position_sec / beat_interval
# Result: 10.468 beats (we're on beat 10, 46.8% through it)

# Position within current beat (0.0 to 1.0)
position_in_beat = (position_sec % beat_interval) / beat_interval
# Result: 0.468 (46.8% through current beat)

# Alternative calculation:
position_in_beat = beat_number - int(beat_number)
```

### Timing Factor Calculation

```python
# For first 40% of beat
opening_window = 0.4

if position_in_beat < opening_window:
    # Linear decrease from 1.0 to 0.0
    timing_factor = 1.0 - (position_in_beat / opening_window)

    # Examples:
    # position_in_beat=0.00 -> timing_factor=1.00 (fully open)
    # position_in_beat=0.10 -> timing_factor=0.75
    # position_in_beat=0.20 -> timing_factor=0.50
    # position_in_beat=0.30 -> timing_factor=0.25
    # position_in_beat=0.40 -> timing_factor=0.00 (closed)
```

### Angle Mapping

```python
# Servo angle range
closed_angle = 90.0  # degrees
open_angle = 120.0   # degrees
angle_range = open_angle - closed_angle  # 30.0 degrees

# Map factor (0.0 to 1.0) to angle
factor = 0.75  # 75% open
angle = closed_angle + (angle_range * factor)
# Result: 90.0 + (30.0 * 0.75) = 112.5 degrees
```

## Timing Characteristics

### Beat Opening Window

```
|<---- Beat Duration (beat_interval) ---->|
|<-Open Window (40%)->|<--Closed (60%)--->|
0%                  40%                 100%

Open Phase:  Quick attack, gradual decay
Close Phase: Held closed
```

### Visual Representation (120 BPM)

```
Beat 1        Beat 2        Beat 3
|   ___       |   ___       |   ___
|  /   \      |  /   \      |  /   \
| /     \_____| /     \_____| /     \_____
0.0    0.5    1.0    1.5    2.0    2.5    3.0 (seconds)
|<-0.2s>|     |<-0.2s>|     |<-0.2s>|
 (40%)         (40%)         (40%)
```

## Performance Considerations

### Computational Complexity

```python
# Per update (called at 20-50 Hz):
# 1 modulo operation:     O(1)
# 2-3 divisions:          O(1)
# 2-3 multiplications:    O(1)
# Total: O(1) - very efficient
```

### Memory Usage

```python
# AudioFeaturesCache size:
track_id: str       # ~50 bytes
tempo: float        # 8 bytes
energy: float       # 8 bytes
danceability: float # 8 bytes
loudness: float     # 8 bytes
timestamp: float    # 8 bytes
# Total: ~90 bytes per track

# vs old AudioAnalysisCache:
# ~10KB per track (100+ beat timestamps, segments)
# New approach: 99% memory reduction
```

### Latency

```python
# Audio features fetch:        <100ms
# Beat calculation per update: <0.1ms
# Servo update:                ~1-5ms
# Total latency:               ~1-5ms (after initial fetch)

# vs old approach:
# Audio analysis fetch:        1-2 seconds
# Beat lookup per update:      ~0.5ms (binary search)
# Total latency:               1-2 seconds (initial fetch)
```

## Edge Cases

### Very Fast Tempo (180 BPM)

```python
beat_interval = 60.0 / 180.0  # 0.333 seconds per beat
opening_duration = 0.333 * 0.4  # 0.133 seconds

# Movement may be too fast for servo
# Consider reducing opening window or minimum movement duration
```

### Very Slow Tempo (60 BPM)

```python
beat_interval = 60.0 / 60.0  # 1.0 seconds per beat
opening_duration = 1.0 * 0.4  # 0.4 seconds

# Movement may feel sluggish
# Works fine, just slower rhythm
```

### Very Low Energy (0.1)

```python
# In combo mode:
energy_factor = max(0.3, 0.1)  # Clamped to 0.3 (minimum)

# Ensures at least 30% opening for visibility
# Pure beat mode unaffected by energy
```

### Zero Energy (0.0)

```python
# In combo mode:
energy_factor = max(0.3, 0.0)  # Clamped to 0.3
# Still visible movement at 30% intensity

# In energy mode:
angle = closed_angle + (angle_range * 0.0)  # Completely closed
```

## Calibration Tips

### If Sync Feels Late

```python
# Increase latency compensation
latency_compensation_ms = 200  # default: 150

# Or adjust in config:
jaw:
  latency_compensation_ms: 200
```

### If Sync Feels Early

```python
# Decrease latency compensation
latency_compensation_ms = 100  # default: 150
```

### If Movement Too Subtle

```python
# Increase angle range
closed_angle = 85.0  # was 90.0
open_angle = 125.0   # was 120.0
# New range: 40 degrees (was 30)
```

### If Movement Too Aggressive

```python
# Decrease angle range
closed_angle = 95.0  # was 90.0
open_angle = 115.0   # was 120.0
# New range: 20 degrees (was 30)
```

### If Too Mechanical

```python
# Use combo mode instead of beat mode
sync_mode = "combo"  # was "beat"

# Energy modulation adds variation
```

## Error Cases

### No Audio Features Available

```python
# Fallback to defaults:
tempo = 120.0        # Common pop tempo
energy = 0.5         # Moderate energy
danceability = 0.5   # Neutral
loudness = -10.0     # Moderate loudness

# System continues operating
# Log warning but don't crash
```

### Invalid Tempo

```python
# Clamp to reasonable range
if tempo < 60.0:
    tempo = 60.0   # Minimum 60 BPM
elif tempo > 180.0:
    tempo = 180.0  # Maximum 180 BPM
```

### Track Position Overflow

```python
# Modulo handles any position value
position_in_beat = (999999.0 % beat_interval) / beat_interval
# Works correctly for any position
```

## Testing Commands

```bash
# Run all tests
pytest tests/test_audio_sync.py -v

# Test specific mode
pytest tests/test_audio_sync.py::TestAudioSyncController::test_calculate_bpm_beat_angle_on_beat -v

# Check coverage
pytest tests/test_audio_sync.py --cov=src/dj_bones/audio/sync --cov-report=term-missing

# Lint check
ruff check src/dj_bones/audio/sync.py
```

## Example Usage

```python
from dj_bones.audio.sync import AudioSyncController, SyncMode
from dj_bones.spotify.client import SpotifyClient
from dj_bones.servo.controller import ServoController
from dj_bones.config.settings import Settings

# Initialize
settings = Settings()
spotify = SpotifyClient(settings)
servo = ServoController(settings)
sync = AudioSyncController(spotify, servo, settings)

# Main loop (20-50 Hz)
while running:
    sync.update()  # Fetches features, calculates angle, moves servo
    time.sleep(0.02)  # 50 Hz

# Change mode
sync.set_sync_mode(SyncMode.COMBO)

# Reset
sync.reset()
```

## References

- **BPM to Beat Interval**: `beat_interval = 60.0 / BPM`
- **Position in Beat**: `(position % interval) / interval`
- **Timing Factor**: `1.0 - (position / 0.4)` for 40% window
- **Energy Clamp**: `max(0.3, min(1.0, energy))` for 30% minimum
- **Angle Mapping**: `closed + (range * factor)`
