# Settings Persistence System

The DJ Bones application now supports persistent settings that are automatically saved to disk and restored on startup. This allows you to configure the application once and have your preferences remembered across restarts.

## Overview

- **File Location**: `~/.config/dj-bones/settings.json`
- **Format**: Human-readable JSON
- **Auto-save**: Settings are saved on graceful shutdown (Ctrl+C)
- **Manual save**: Available via API endpoint
- **Priority**: Environment variables > Persisted settings > Defaults

## Settings That Are Persisted

### Jaw Sync Settings (Music Reactive)
- `jaw_sync_mode`: Sync mode (beat/loudness/combo)
- `jaw_sync_enabled`: Whether jaw sync is enabled
- `jaw_closed_angle`: Closed jaw angle in degrees (0-180)
- `jaw_open_angle`: Open jaw angle in degrees (0-180)
- `jaw_sensitivity`: Jaw movement sensitivity (0.1-5.0)
- `jaw_latency_ms`: Latency compensation in milliseconds (-500 to 1000)

### TTS Jaw Sync Settings
- `tts_jaw_sync_enabled`: Enable TTS jaw synchronization
- `tts_jaw_sync_sensitivity`: TTS jaw sensitivity (0.5-2.0)
- `tts_jaw_sync_smoothing`: Smoothing factor (0.0-1.0)
- `tts_jaw_sync_threshold`: Amplitude threshold (0.0-1.0)

### Audio Device Settings
- `tts_audio_device_index`: Selected audio device index (null for default)
- `tts_audio_device_name`: Audio device name for display

### TTS Audio Effects
- `tts_effects_enabled`: Enable audio effects processing
- `tts_effect_preset`: Effect preset name (normal/deep_voice/ghost/robot/demon)
- `tts_pitch_shift`: Pitch shift in semitones (-12.0 to 12.0)
- `tts_speed_factor`: Playback speed (0.5 to 1.5)
- `tts_reverb_amount`: Reverb effect (0.0 to 1.0)
- `tts_distortion`: Distortion effect (0.0 to 1.0)

## How It Works

### Loading Priority

Settings are loaded in the following priority order (highest to lowest):

1. **Environment Variables** - Always take precedence
2. **Persisted Settings** - Loaded from `~/.config/dj-bones/settings.json`
3. **Default Values** - Built-in defaults if nothing is configured

This means you can override persisted settings temporarily using environment variables without losing your saved configuration.

### Automatic Saving

Settings are automatically saved in the following scenarios:

1. **Graceful Shutdown** - When you press Ctrl+C or send SIGTERM
2. **API Changes** - When settings are changed via the web UI/API
3. **Fatal Errors** - Best-effort save before application exits

### File Format

Settings are stored as JSON with the following structure:

```json
{
  "version": "1.0",
  "jaw_sync_mode": "combo",
  "jaw_sync_enabled": true,
  "jaw_closed_angle": 180.0,
  "jaw_open_angle": 122.0,
  "jaw_sensitivity": 1.2,
  "jaw_latency_ms": 150,
  "tts_jaw_sync_enabled": true,
  "tts_jaw_sync_sensitivity": 1.5,
  "tts_jaw_sync_smoothing": 0.3,
  "tts_jaw_sync_threshold": 0.02,
  "tts_audio_device_index": null,
  "tts_audio_device_name": null,
  "tts_effects_enabled": true,
  "tts_effect_preset": "demon",
  "tts_pitch_shift": -10.0,
  "tts_speed_factor": 0.8,
  "tts_reverb_amount": 0.4,
  "tts_distortion": 0.0,
  "last_updated": "2025-10-25T03:53:37.123456+00:00"
}
```

See `docs/settings_example.json` for a complete example.

## API Endpoints

The following REST API endpoints are available for managing persisted settings:

### `GET /api/settings`
Get all current application settings.

**Response:**
```json
{
  "status": "success",
  "runtime_settings": {
    "jaw": { ... },
    "tts": { ... }
  },
  "persisted_settings": {
    "version": "1.0",
    "last_updated": "2025-10-25T03:53:37Z"
  },
  "persistence_available": true
}
```

### `POST /api/settings/save`
Manually trigger saving current settings to disk.

**Response:**
```json
{
  "status": "success",
  "message": "Settings saved to disk",
  "file_path": "/home/user/.config/dj-bones/settings.json"
}
```

### `POST /api/settings/reset`
Reset settings to defaults (deletes the persisted settings file).

**Response:**
```json
{
  "status": "success",
  "message": "Settings reset to defaults. Restart application to apply."
}
```

**Note:** Requires application restart to take effect.

### `POST /api/settings/backup`
Create a timestamped backup of the current settings file.

**Response:**
```json
{
  "status": "success",
  "message": "Settings backup created",
  "backup_path": "/home/user/.config/dj-bones/settings_backup_20251025_035337.json"
}
```

## Usage Examples

### Command Line (curl)

```bash
# Get current settings
curl http://localhost:8080/api/settings

# Manually save settings
curl -X POST http://localhost:8080/api/settings/save

# Create a backup
curl -X POST http://localhost:8080/api/settings/backup

# Reset to defaults
curl -X POST http://localhost:8080/api/settings/reset
```

### Python Client

```python
import requests

base_url = "http://localhost:8080"

# Get settings
response = requests.get(f"{base_url}/api/settings")
settings = response.json()
print(f"Current jaw closed angle: {settings['runtime_settings']['jaw']['closed_angle']}")

# Save settings
response = requests.post(f"{base_url}/api/settings/save")
print(response.json()["message"])

# Create backup
response = requests.post(f"{base_url}/api/settings/backup")
print(f"Backup created: {response.json()['backup_path']}")
```

### Web UI Integration

The persistence system is designed to work seamlessly with the web UI. When you change settings through the web interface (e.g., adjust jaw angles, change sync mode), those settings are automatically persisted when the application shuts down.

You can add a "Save Settings" button to the web UI that calls `POST /api/settings/save` to immediately persist changes without restarting.

## Error Handling

The persistence system is designed to be robust and fail gracefully:

### Corrupt JSON File
- **Behavior**: Uses default settings and logs error
- **Recovery**: Settings file is overwritten on next save

### Invalid Values
- **Behavior**: Invalid fields use defaults, valid fields are preserved
- **Prevention**: Validation occurs before saving

### File Permission Errors
- **Behavior**: Logs warning, application continues with current settings
- **Impact**: Changes will not be persisted

### Missing Fields (Schema Changes)
- **Behavior**: Missing fields use default values
- **Compatibility**: Ensures backward compatibility with older settings files

## Testing the Persistence System

### Manual Testing

1. **Start the application**
   ```bash
   python -m dj_bones.main
   ```

2. **Make some changes** via the web UI or API

3. **Shut down gracefully** (Ctrl+C)

4. **Check the settings file**
   ```bash
   cat ~/.config/dj-bones/settings.json
   ```

5. **Restart the application** - Your settings should be restored

### Verify Environment Variable Override

1. Set an environment variable:
   ```bash
   export JAW_CLOSED_ANGLE=95.0
   ```

2. Start the application - It should use 95.0 even if settings.json has a different value

3. Unset the variable and restart - Should revert to persisted value

### Test Reset to Defaults

```bash
# Reset settings
curl -X POST http://localhost:8080/api/settings/reset

# Restart application
python -m dj_bones.main

# Settings should be back to defaults
```

## Automated Tests

Run the comprehensive test suite:

```bash
# Run persistence tests
pytest tests/test_persistence.py -v

# Run with coverage
pytest tests/test_persistence.py --cov=dj_bones.config.persistence --cov-report=html
```

The test suite covers:
- Default value initialization
- Validation of all settings
- Save and load operations
- Corrupt file handling
- Missing field handling
- Environment variable override
- Atomic writes (no data loss)
- Permission error handling
- Version compatibility

## Troubleshooting

### Settings Not Being Saved

**Symptoms**: Settings revert to defaults on restart

**Possible Causes**:
1. Application crashed (not graceful shutdown)
2. File permission issues
3. Disk full

**Solutions**:
- Always use Ctrl+C to stop the application
- Check file permissions: `ls -la ~/.config/dj-bones/`
- Check disk space: `df -h`
- Check logs for errors: `tail -f dj_bones.log`

### Settings Not Being Loaded

**Symptoms**: Application uses defaults despite settings file existing

**Possible Causes**:
1. Environment variables are overriding
2. Corrupt settings file
3. Invalid values in settings file

**Solutions**:
- Check environment variables: `env | grep -E '(JAW|TTS)'`
- Validate JSON: `python -m json.tool ~/.config/dj-bones/settings.json`
- Check application logs for validation errors
- Try resetting: `curl -X POST http://localhost:8080/api/settings/reset`

### Can't Find Settings File

**Location Varies by OS**:
- **Linux/macOS**: `~/.config/dj-bones/settings.json`
- **Windows**: `C:\Users\<username>\.config\dj-bones\settings.json`

**Verify Location**:
```bash
# Check from API
curl http://localhost:8080/api/settings/save
# Returns actual file path in response
```

## Best Practices

1. **Use the Web UI**: Make changes through the web interface rather than editing the JSON file directly

2. **Create Backups**: Before making major changes, create a backup:
   ```bash
   curl -X POST http://localhost:8080/api/settings/backup
   ```

3. **Test Changes**: After modifying settings, verify they work before relying on them

4. **Use Environment Variables for Testing**: Override settings temporarily without modifying the persisted file

5. **Graceful Shutdown**: Always use Ctrl+C to ensure settings are saved

6. **Document Custom Values**: If you use non-default values, document why (e.g., jaw angles specific to your hardware)

## Implementation Details

### Code Structure

- **`persistence.py`**: Core persistence logic
  - `PersistentSettings`: Dataclass for settings that are persisted
  - `SettingsPersistence`: Handles file I/O and validation

- **`settings.py`**: Integration with main Settings class
  - Modified `Settings.load()` to load persisted settings
  - Added `save_current_settings()` method
  - Priority handling (env > persisted > defaults)

- **`server.py`**: REST API endpoints
  - `GET /api/settings`
  - `POST /api/settings/save`
  - `POST /api/settings/reset`
  - `POST /api/settings/backup`

- **`main.py`**: Startup and shutdown integration
  - Loads persisted settings on startup
  - Saves settings on graceful shutdown
  - Best-effort save on fatal errors

### Atomic Writes

Settings are saved using atomic writes to prevent data corruption:

1. Write to temporary file (`settings.json.tmp`)
2. Atomically replace old file with new file
3. Ensures settings file is never partially written

### Thread Safety

The persistence system is designed to be thread-safe, although settings are typically only read on startup and written on shutdown, minimizing concurrency concerns.

## Future Enhancements

Potential future improvements to the persistence system:

1. **Auto-save Timer**: Periodically save settings every 5 minutes
2. **Settings Profiles**: Multiple named configuration profiles
3. **Import/Export**: Download/upload settings via web UI
4. **Settings History**: Track changes over time
5. **Selective Persistence**: Choose which settings to persist
6. **Cloud Sync**: Sync settings across multiple devices

## See Also

- [Configuration Guide](README.md) - General configuration documentation
- [API Documentation](API.md) - Complete API reference
- [Web UI Guide](WEB_UI.md) - Using the web interface
