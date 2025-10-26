# DJ Bones Audio Synchronization

## Overview

The DJ Bones audio synchronization system creates music-reactive jaw movements by analyzing Spotify's audio data in real-time. The jaw servo opens and closes synchronized to beats, loudness, or a combination of both.

## Architecture

### Components

1. **AudioSyncController** (`src/dj_bones/audio/sync.py`)
   - Main controller coordinating audio analysis and servo movements
   - Fetches and caches audio analysis data from Spotify
   - Tracks playback position in real-time
   - Calculates jaw servo angles based on musical features

2. **Sync Modes** (SyncMode enum)
   - **BEAT**: Jaw opens on beat, closes between beats
   - **LOUDNESS**: Jaw opening proportional to segment loudness
   - **COMBO**: Beat timing + loudness intensity (RECOMMENDED)

3. **Audio Analysis Cache**
   - Stores beats and segments from Spotify's audio analysis
   - Cached per track to minimize API calls
   - Includes timing, confidence, and loudness data

### How It Works

```
Spotify Playback → Audio Analysis → Position Tracking → Angle Calculation → Servo Movement
      ↓                  ↓                   ↓                  ↓                ↓
  Current Track    Beats/Segments    progress_ms + time    Beat/Loudness     Jaw Servo
```

## Synchronization Algorithm

### Beat Mode

1. Finds current beat based on playback position
2. Opens jaw during first 30% of beat duration
3. Closes jaw for remaining 70%
4. Uses confidence to weight movement

**Best for**: Clear, rhythmic music (electronic, hip-hop, rock)

### Loudness Mode

1. Finds current segment based on playback position
2. Maps loudness (dB) to jaw angle
3. Normalizes from typical range (-60 to 0 dB)
4. Continuously adjusts based on loudness_max

**Best for**: Dynamic music with varying intensity (classical, jazz)

### Combo Mode (RECOMMENDED)

1. Uses beat timing to determine WHEN to move
2. Uses loudness to determine HOW MUCH to open
3. Opens during first 40% of beat
4. Opening amount scaled by:
   - Segment loudness (30-100% range)
   - Beat confidence (quality of beat detection)
   - Timing within beat (quick open, slower close)

**Best for**: All music types - provides rhythmic movement with dynamic intensity

## Real-Time Position Tracking

### Challenge
Spotify API provides `progress_ms` but checking it too frequently hits rate limits.

### Solution
1. Poll playback state every 0.5 seconds
2. Store `progress_ms` and system timestamp
3. Interpolate position between polls: `estimated = progress_ms + (time.now() - timestamp) * 1000`
4. Apply latency compensation (default 150ms) to account for:
   - Network delay (~50-100ms)
   - Processing time (~20-50ms)
   - Servo response time (~30-50ms)

### Update Loop
- Main loop runs at 30Hz (configurable)
- Servo movements throttled to minimum 50ms intervals
- Only moves if angle change exceeds 2 degrees (reduces jitter)

## Configuration

### Environment Variables

```bash
# Jaw servo channel (0-15 on PCA9685)
JAW_SERVO_CHANNEL=0

# Jaw angles in degrees
JAW_CLOSED_ANGLE=90.0   # Mouth closed
JAW_OPEN_ANGLE=120.0    # Mouth open (30 degree range)

# Sync mode: beat, loudness, or combo
JAW_SYNC_MODE=combo

# Latency compensation in milliseconds
JAW_LATENCY_COMPENSATION_MS=150
```

### Tuning Guide

#### Jaw Angles
- Start with 90° closed, 120° open
- If jaw doesn't move enough: increase open angle
- If jaw moves too much: decrease open angle
- Keep range reasonable (15-45° typical)

#### Latency Compensation
- Default 150ms works for most setups
- If jaw is behind the beat: increase (try 200ms)
- If jaw is ahead of the beat: decrease (try 100ms)
- Test with music that has clear, strong beats

#### Sync Mode Selection
- **Combo**: Best default, works with most music
- **Beat**: Try for very rhythmic music if combo feels too dynamic
- **Loudness**: Try for smooth, flowing music if beat mode is too jumpy

## Testing

### Hardware Setup

1. **Connect Servo**:
   - Connect jaw servo to PCA9685 channel 0 (or configured channel)
   - Ensure servo has adequate power supply (servos can draw significant current)
   - Test servo center position (90°) before running

2. **Test Servo Range**:
   ```python
   from dj_bones.servo.controller import ServoController
   from dj_bones.config.settings import Settings

   settings = Settings.load()
   servo = ServoController(settings)

   # Test closed position
   servo.set_angle(0, 90.0)
   time.sleep(1)

   # Test open position
   servo.set_angle(0, 120.0)
   time.sleep(1)

   # Back to closed
   servo.set_angle(0, 90.0)
   ```

### Running Audio Sync

1. **Start Application**:
   ```bash
   python -m dj_bones.main
   ```

2. **Start Playing Music**:
   - Open Spotify on any device
   - Start playing a song
   - Watch DJ Bones come to life!

3. **Observe Behavior**:
   - Jaw should open on beats
   - Movement should be smooth, not jerky
   - Jaw should return to closed when paused

### Troubleshooting

#### Jaw Not Moving
- Check servo connection and power
- Verify `JAW_SERVO_CHANNEL` matches physical connection
- Check logs for errors
- Try manually moving servo with `ServoController.set_angle()`

#### Movement Behind Beat
- Increase `JAW_LATENCY_COMPENSATION_MS` (try +50ms increments)
- Check network latency to Spotify API

#### Movement Ahead of Beat
- Decrease `JAW_LATENCY_COMPENSATION_MS` (try -50ms increments)

#### Jerky Movement
- Check servo power supply (low voltage causes jitter)
- Verify update rate (30Hz in main loop)
- Increase minimum movement duration in code if needed

#### No Audio Analysis
- Some tracks don't have audio analysis (rare)
- Check Spotify API quota/rate limits
- Verify internet connection

### Mock Mode Testing

If running without hardware:

```python
# ServoController automatically enters mock mode on non-Raspberry Pi systems
# Logs will show: "Mock mode: Setting channel X to Y degrees"
```

## Performance Considerations

### API Rate Limits
- Spotify allows ~180 requests/minute
- Audio analysis fetched once per track (cached)
- Playback state polled every 0.5 seconds (120 req/min)
- Well within limits with overhead

### CPU Usage
- Audio sync loop at 30Hz is lightweight
- Main cost is servo PWM (handled by PCA9685 hardware)
- Expect <5% CPU on Raspberry Pi 3+

### Memory Usage
- Audio analysis cache per track: ~50-200KB
- Single track cached at a time
- Cleared on track change

## Advanced Customization

### Adjusting Beat Sensitivity

Edit `src/dj_bones/audio/sync.py`:

```python
# In _calculate_beat_angle():
if beat_progress < 0.3:  # Change to 0.2 for shorter opening, 0.4 for longer
    ...
```

### Adjusting Loudness Mapping

Edit `src/dj_bones/audio/sync.py`:

```python
# In _calculate_loudness_angle():
normalized = max(0.0, min(1.0, (loudness + 60) / 60))
# Adjust 60 to change sensitivity (higher = less sensitive to quiet sounds)
```

### Multiple Servos

To add more servos (head tilt, eyes, etc.):

1. Add configuration to `JawServoConfig` or create new config class
2. Add servo channels to `AudioSyncController.__init__`
3. Create calculation methods for new movements
4. Update `_update_jaw_position` to control multiple servos

## Code Structure

```
src/dj_bones/audio/
├── __init__.py           # Package exports
└── sync.py              # Main audio sync controller
    ├── SyncMode         # Enum for sync modes
    ├── BeatInfo         # Beat data structure
    ├── SegmentInfo      # Segment data structure
    ├── AudioAnalysisCache  # Cached analysis data
    └── AudioSyncController # Main controller class
        ├── update()                    # Main update loop
        ├── _fetch_audio_analysis()     # Get audio data
        ├── _update_jaw_position()      # Calculate and apply angle
        ├── _calculate_beat_angle()     # Beat mode logic
        ├── _calculate_loudness_angle() # Loudness mode logic
        └── _calculate_combo_angle()    # Combo mode logic
```

## Future Enhancements

Possible improvements:

1. **Adaptive Latency**: Auto-tune latency based on beat alignment
2. **Multi-Servo Choreography**: Coordinate multiple servos
3. **Genre Detection**: Auto-select sync mode based on music genre
4. **Learning Mode**: Record user preferences per song/artist
5. **Tempo-Aware Scaling**: Adjust movement speed to song tempo
6. **Energy-Based Intensity**: Use Spotify's energy metric for movement amplitude
7. **Visual Feedback**: Web UI visualization of beats and movements

## References

- [Spotify Audio Analysis Documentation](https://developer.spotify.com/documentation/web-api/reference/get-audio-analysis)
- [Spotify Audio Features](https://developer.spotify.com/documentation/web-api/reference/get-audio-features)
- [PCA9685 Servo Driver Datasheet](https://www.nxp.com/docs/en/data-sheet/PCA9685.pdf)
