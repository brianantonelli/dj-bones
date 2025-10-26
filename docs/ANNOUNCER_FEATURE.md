# DJ Bones Automatic Announcements Feature

## Overview

DJ Bones now automatically makes spooky announcements when tracks change or when the system starts up. The announcer uses the existing TTS system to speak naturally-sounding phrases that include track and artist information.

## Features

### 1. Spooky Phrase Templates

The announcer includes **15 unique track announcement templates** that vary in length and structure to sound natural:

1. "Beware... now rising from the grave... {track} by {artist}"
2. "The spirits have chosen... {track}... from the dark realm of {artist}"
3. "Listen closely mortals... {artist} brings you {track}"
4. "From beyond the veil... it's {track}"
5. "Awaken to the sounds of {artist}... playing {track}"
6. "The darkness demands... {track} by {artist}"
7. "Creeping from the shadows... {artist} with {track}"
8. "Summoning the haunting melodies of {track}"
9. "Your spine will tingle to {artist}... {track}"
10. "Emerging from the crypt... {track}"
11. "The bones are rattling to {artist}... {track}"
12. "Welcome foolish mortals... to {track} by {artist}"
13. "From the depths of the underworld... {artist} presents {track}"
14. "Hear the whispers of the damned... {track}"
15. "The witching hour brings... {artist} playing {track}"

### 2. Startup Announcements

**8 special greeting phrases** for when DJ Bones first awakens:

1. "DJ Bones awakens... ready to haunt your Halloween"
2. "The skeleton DJ rises from eternal slumber"
3. "Greetings from the underworld... DJ Bones is alive"
4. "DJ Bones emerges from the tomb... let the haunting begin"
5. "The dead have risen... and DJ Bones is spinning the tracks"
6. "From beyond the grave... DJ Bones is here"
7. "Beware mortals... DJ Bones has awakened"
8. "The crypt doors creak open... DJ Bones is ready"

### 3. Smart Announcement Logic

- **Track Change Detection**: Monitors Spotify playback and announces when track_id changes
- **Cooldown System**: Minimum 10-second interval between announcements (configurable)
- **Startup Detection**: Special announcement on first playback only if music is already playing
- **TTS Integration**: Won't interrupt if already speaking
- **Error Handling**: Gracefully handles missing track info or TTS failures

## Configuration

### Environment Variables

Add to your `.env` file:

```bash
# Enable/disable announcements
ANNOUNCEMENTS_ENABLED=true

# Enable/disable startup announcements
ANNOUNCEMENTS_ON_STARTUP=true

# Minimum seconds between announcements
ANNOUNCEMENTS_MIN_INTERVAL=10.0
```

### Default Values

- `ANNOUNCEMENTS_ENABLED`: `true`
- `ANNOUNCEMENTS_ON_STARTUP`: `true`
- `ANNOUNCEMENTS_MIN_INTERVAL`: `10.0` seconds

## How It Works

### Track Change Detection

1. The `update_state_loop()` in `main.py` checks Spotify playback every 2 seconds
2. When a new track is detected (different `track_id`), it calls `announcer.check_and_announce()`
3. The announcer checks:
   - Is the feature enabled?
   - Has enough time passed since last announcement? (cooldown)
   - Is the TTS system busy speaking?
   - Is this actually a new track?
4. If all checks pass, it randomly selects a phrase template and speaks it

### Startup Announcement

1. On the first state update loop iteration, `is_first_update=True`
2. If music is already playing, the announcer makes a special startup announcement
3. This only happens once (tracked by `_startup_announced` flag)

### Cooldown Mechanism

- Tracks `_last_announcement_time` timestamp
- Compares with current time before allowing new announcements
- Prevents announcements from being too frequent if tracks change rapidly
- Configurable via `min_interval_seconds` parameter

## Integration Points

### Files Created

- `/Users/brian.antonelli/Dev/dj-bones/src/dj_bones/announcer.py` - Main announcer module

### Files Modified

1. **`src/dj_bones/config/settings.py`**
   - Added `AnnouncementConfig` dataclass
   - Added `announcements` field to `Settings`
   - Added environment variable loading
   - Added documentation for new env vars

2. **`src/dj_bones/main.py`**
   - Imported `Announcer` class
   - Added `announcer` parameter to `update_state_loop()`
   - Initialized announcer after TTS initialization
   - Registered announcer with web server
   - Updated startup messages to show announcement status
   - Integrated announcement checking in state update loop

3. **`src/dj_bones/web/server.py`**
   - Added `_announcer` global reference
   - Added `set_announcer()` function for registration
   - Ready for future API endpoints to control announcer

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         main.py                              │
│  ┌──────────────┐    ┌─────────────┐    ┌───────────────┐  │
│  │   Spotify    │───>│   State     │───>│   Announcer   │  │
│  │   Client     │    │   Update    │    │               │  │
│  └──────────────┘    │   Loop      │    └───────┬───────┘  │
│                      └─────────────┘            │           │
│                                                  │           │
│                                                  v           │
│                      ┌─────────────┐    ┌───────────────┐  │
│                      │   Speech    │<───│   Random      │  │
│                      │ Controller  │    │   Phrase      │  │
│                      └─────────────┘    └───────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### Flow Diagram

```
Track Playing
     │
     v
State Update Loop (every 2s)
     │
     ├─> Get current playback
     │
     ├─> Extract track_id, track_name, artist
     │
     v
Announcer.check_and_announce()
     │
     ├─> Enabled? ────────> NO ──> Return False
     │   YES
     │
     ├─> Startup? ────────> YES ─> Announce startup
     │   NO
     │
     ├─> Track changed? ──> NO ──> Return False
     │   YES
     │
     ├─> Cooldown OK? ────> NO ──> Return False
     │   YES
     │
     ├─> TTS busy? ───────> YES ─> Return False
     │   NO
     │
     v
Select random phrase template
     │
     v
Format with track/artist info
     │
     v
SpeechController.speak()
     │
     v
Update last_announcement_time
     │
     v
Return True
```

## Testing

### Manual Testing

Run the test script:

```bash
source .venv/bin/activate
python test_announcer.py
```

This tests:
- Phrase template formatting
- Startup announcements
- Track change announcements
- Cooldown mechanism
- Enable/disable functionality
- Same track detection

### Integration Testing

1. Start DJ Bones: `python -m dj_bones.main`
2. Start playing music on Spotify
3. Listen for startup announcement (if music already playing)
4. Change tracks and listen for announcements
5. Change tracks rapidly (should respect cooldown)

### Disable for Testing

Set in `.env`:
```bash
ANNOUNCEMENTS_ENABLED=false
```

## Error Handling

The announcer is designed to fail gracefully:

1. **No TTS Available**: Announcer won't initialize, logged as info
2. **TTS Busy**: Announcement skipped, track ID updated to prevent retry
3. **Missing Track Info**: Announcement skipped silently
4. **TTS Failure**: Logged as error, doesn't crash application
5. **Configuration Errors**: Uses defaults, logs warning

## Performance Impact

- **Minimal**: Announcements only triggered on track changes (not every loop)
- **State Loop**: Added ~2-3 lines of code execution per iteration
- **Cooldown**: Prevents excessive TTS calls
- **Non-blocking**: TTS runs in separate thread
- **Memory**: Single Announcer instance, minimal state tracking

## Future Enhancements (Optional)

1. **Web UI Controls**:
   - Toggle announcements on/off
   - Adjust minimum interval
   - Test announcement button
   - View last announcement

2. **Custom Phrases**:
   - Load phrases from config file
   - User-defined templates
   - Theme-based phrase sets

3. **Context-Aware**:
   - Different phrases for different genres
   - Time-of-day variations
   - Holiday-specific templates

4. **Voice Variety**:
   - Alternate between different TTS effects
   - Emphasis on certain words
   - Variable speaking speed

## Summary

The automatic announcements feature successfully:

- Creates 15 natural-sounding track announcement variations
- Provides 8 unique startup greetings
- Detects track changes via Spotify playback monitoring
- Respects 10-second cooldown between announcements
- Integrates seamlessly with existing TTS system
- Configurable via environment variables
- Handles errors gracefully without crashing
- Non-blocking and performant
- Fully tested and working

DJ Bones is now a proper Halloween DJ that introduces each track with spooky flair!
