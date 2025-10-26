"""Lightweight web server for DJ Bones status monitoring."""

import logging
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from dj_bones.state import get_state

logger = logging.getLogger(__name__)

# Global references (set by main.py)
_spotify_client: Any | None = None
_audio_sync_controller: Any | None = None
_speech_controller: Any | None = None
_settings: Any | None = None
_bluetooth_manager: Any | None = None
_announcer: Any | None = None

# Create FastAPI app
app = FastAPI(
    title="DJ Bones Status Monitor",
    description="Real-time status monitoring for DJ Bones Raspberry Pi application",
    version="0.1.0",
)

# Mount static files (HTML, CSS, JS)
static_dir = Path(__file__).parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


@app.get("/", response_class=HTMLResponse)
async def root() -> HTMLResponse:
    """Serve the main status page."""
    html_path = static_dir / "index.html"
    if not html_path.exists():
        logger.error(f"HTML file not found: {html_path}")
        return HTMLResponse(
            content="<h1>Error: Frontend files not found</h1>", status_code=500
        )

    try:
        with open(html_path, encoding="utf-8") as f:
            content = f.read()
        return HTMLResponse(content=content)
    except Exception as e:
        logger.error(f"Error reading HTML file: {e}")
        return HTMLResponse(content=f"<h1>Error loading page: {e}</h1>", status_code=500)


@app.get("/api/status")
async def get_status() -> JSONResponse:
    """
    Get complete application status.

    Returns:
        JSON response with all state information
    """
    try:
        state = get_state()
        snapshot = state.get_snapshot()
        return JSONResponse(content=snapshot)
    except Exception as e:
        logger.error(f"Error getting status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/playback")
async def get_playback() -> dict[str, Any]:
    """
    Get current playback status.

    Returns:
        Playback information dictionary
    """
    try:
        state = get_state()
        snapshot = state.get_snapshot()
        return snapshot["playback"]
    except Exception as e:
        logger.error(f"Error getting playback status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/devices")
async def get_devices() -> dict[str, Any]:
    """
    Get list of available Spotify devices.

    Returns:
        Dictionary with devices list
    """
    try:
        state = get_state()
        snapshot = state.get_snapshot()
        return {"devices": snapshot["devices"]}
    except Exception as e:
        logger.error(f"Error getting devices: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/servos")
async def get_servos() -> dict[str, Any]:
    """
    Get servo status information.

    Returns:
        Dictionary with servo states
    """
    try:
        state = get_state()
        snapshot = state.get_snapshot()
        return {"servos": snapshot["servos"]}
    except Exception as e:
        logger.error(f"Error getting servo status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/health")
async def health_check() -> dict[str, Any]:
    """
    Health check endpoint.

    Returns:
        Basic health status
    """
    try:
        state = get_state()
        snapshot = state.get_snapshot()
        return {
            "status": "ok",
            "spotify_connected": snapshot["spotify_connected"],
            "servo_controller_ready": snapshot["servo_controller_ready"],
            "uptime_seconds": snapshot["uptime_seconds"],
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}", exc_info=True)
        return {"status": "error", "error": str(e)}


@app.post("/api/playback/play")
async def play() -> dict[str, Any]:
    """Resume playback."""
    if _spotify_client is None:
        raise HTTPException(status_code=503, detail="Spotify client not initialized")

    try:
        success = _spotify_client.play()
        if success:
            return {"status": "success", "message": "Playback started"}
        else:
            raise HTTPException(status_code=400, detail="Failed to start playback")
    except Exception as e:
        logger.error(f"Error starting playback: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/playback/pause")
async def pause() -> dict[str, Any]:
    """Pause playback."""
    if _spotify_client is None:
        raise HTTPException(status_code=503, detail="Spotify client not initialized")

    try:
        success = _spotify_client.pause()
        if success:
            return {"status": "success", "message": "Playback paused"}
        else:
            raise HTTPException(status_code=400, detail="Failed to pause playback")
    except Exception as e:
        logger.error(f"Error pausing playback: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/playback/next")
async def next_track() -> dict[str, str]:
    """Skip to next track."""
    if _spotify_client is None:
        raise HTTPException(status_code=503, detail="Spotify client not initialized")

    try:
        success = _spotify_client.next_track()
        if success:
            return {"status": "success", "message": "Skipped to next track"}
        else:
            raise HTTPException(status_code=400, detail="Failed to skip to next track")
    except Exception as e:
        logger.error(f"Error skipping to next track: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/playback/previous")
async def previous_track() -> dict[str, str]:
    """Skip to previous track."""
    if _spotify_client is None:
        raise HTTPException(status_code=503, detail="Spotify client not initialized")

    try:
        success = _spotify_client.previous_track()
        if success:
            return {"status": "success", "message": "Skipped to previous track"}
        else:
            raise HTTPException(status_code=400, detail="Failed to skip to previous track")
    except Exception as e:
        logger.error(f"Error skipping to previous track: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


# Jaw Sync API Endpoints


@app.get("/api/jaw/status")
async def get_jaw_status() -> dict[str, Any]:
    """
    Get current jaw sync status.

    Returns:
        Dictionary with jaw sync state information
    """
    try:
        state = get_state()
        snapshot = state.get_snapshot()
        return snapshot["jaw_sync"]
    except Exception as e:
        logger.error(f"Error getting jaw status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/jaw/mode")
async def set_jaw_mode(request: dict[str, str]) -> dict[str, Any]:
    """
    Change jaw sync mode.

    Args:
        request: Dictionary with 'mode' key (beat/loudness/combo)

    Returns:
        Success message
    """
    if _audio_sync_controller is None:
        raise HTTPException(
            status_code=503, detail="Audio sync controller not initialized"
        )

    try:
        mode = request.get("mode", "").lower()
        if mode not in ["beat", "loudness", "combo"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid mode. Must be 'beat', 'loudness', or 'combo'",
            )

        # Import SyncMode enum
        from dj_bones.audio.sync import SyncMode

        mode_map = {
            "beat": SyncMode.BEAT,
            "loudness": SyncMode.LOUDNESS,
            "combo": SyncMode.COMBO,
        }

        _audio_sync_controller.set_sync_mode(mode_map[mode])

        # Update state
        state = get_state()
        state.update_jaw_sync(sync_mode=mode)

        return {"status": "success", "message": f"Sync mode set to {mode}"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting jaw mode: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/jaw/enable")
async def set_jaw_enable(request: dict[str, bool]) -> dict[str, Any]:
    """
    Enable or disable jaw sync.

    Args:
        request: Dictionary with 'enabled' key (boolean)

    Returns:
        Success message
    """
    try:
        enabled = request.get("enabled", False)

        # Update state
        state = get_state()
        state.update_jaw_sync(enabled=enabled)

        action = "enabled" if enabled else "disabled"
        return {"status": "success", "message": f"Jaw sync {action}"}
    except Exception as e:
        logger.error(f"Error setting jaw enable state: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/jaw/config")
async def set_jaw_config(request: dict[str, Any]) -> dict[str, Any]:
    """
    Update jaw angle configuration.

    Args:
        request: Dictionary with optional keys:
            - jaw_closed_angle: Closed jaw angle in degrees
            - jaw_open_angle: Open jaw angle in degrees
            - latency_compensation_ms: Latency compensation in milliseconds

    Returns:
        Success message
    """
    if _audio_sync_controller is None:
        raise HTTPException(
            status_code=503, detail="Audio sync controller not initialized"
        )

    try:
        jaw_closed = request.get("jaw_closed_angle")
        jaw_open = request.get("jaw_open_angle")
        latency = request.get("latency_compensation_ms")

        # Validate values
        if jaw_closed is not None and (jaw_closed < 0 or jaw_closed > 180):
            raise HTTPException(
                status_code=400, detail="jaw_closed_angle must be between 0 and 180"
            )
        if jaw_open is not None and (jaw_open < 0 or jaw_open > 180):
            raise HTTPException(
                status_code=400, detail="jaw_open_angle must be between 0 and 180"
            )
        if latency is not None and (latency < -500 or latency > 1000):
            raise HTTPException(
                status_code=400,
                detail="latency_compensation_ms must be between -500 and 1000",
            )

        # Update controller configuration
        if jaw_closed is not None:
            _audio_sync_controller.jaw_closed_angle = jaw_closed
        if jaw_open is not None:
            _audio_sync_controller.jaw_open_angle = jaw_open
        if latency is not None:
            _audio_sync_controller.latency_compensation_ms = latency

        # Update state
        state = get_state()
        state.update_jaw_sync(
            jaw_closed_angle=jaw_closed,
            jaw_open_angle=jaw_open,
            latency_compensation_ms=latency,
        )

        return {"status": "success", "message": "Jaw configuration updated"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting jaw config: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/audio/features")
async def get_audio_features() -> dict[str, Any]:
    """
    Get audio features for the current track.

    Returns:
        Dictionary with audio features (tempo, energy, danceability, etc.)
    """
    if _spotify_client is None:
        raise HTTPException(status_code=503, detail="Spotify client not initialized")

    try:
        # Get current playback to get track ID
        playback = _spotify_client.get_current_playback()
        if not playback or not playback.get("item"):
            return {
                "status": "no_track",
                "message": "No track currently playing",
                "features": None,
            }

        track_id = playback["item"]["id"]

        # Get audio features
        features = _spotify_client.get_audio_features(track_id)

        if not features:
            return {
                "status": "no_features",
                "message": "Audio features not available",
                "features": None,
            }

        # Extract relevant features
        result = {
            "tempo": features.get("tempo"),
            "energy": features.get("energy"),
            "danceability": features.get("danceability"),
            "valence": features.get("valence"),
            "loudness": features.get("loudness"),
            "key": features.get("key"),
            "mode": features.get("mode"),
            "time_signature": features.get("time_signature"),
        }

        return {"status": "success", "features": result}
    except Exception as e:
        logger.error(f"Error getting audio features: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/cache/stats")
async def get_cache_stats() -> dict[str, Any]:
    """
    Get Spotify API cache statistics.

    Returns:
        Dictionary with cache hit/miss counts and rates
    """
    if _spotify_client is None:
        raise HTTPException(status_code=503, detail="Spotify client not initialized")

    try:
        stats = _spotify_client.get_cache_stats()
        return {"status": "success", "cache_stats": stats}
    except Exception as e:
        logger.error(f"Error getting cache stats: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/cache/invalidate")
async def invalidate_cache() -> dict[str, str]:
    """
    Invalidate all cached Spotify API data.

    Returns:
        Success message
    """
    if _spotify_client is None:
        raise HTTPException(status_code=503, detail="Spotify client not initialized")

    try:
        _spotify_client.invalidate_cache()
        return {"status": "success", "message": "Cache invalidated"}
    except Exception as e:
        logger.error(f"Error invalidating cache: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


def set_spotify_client(client: Any) -> None:
    """
    Set the global Spotify client instance.

    This should be called from main.py after initializing the SpotifyClient.

    Args:
        client: Initialized SpotifyClient instance
    """
    global _spotify_client
    _spotify_client = client
    logger.info("Spotify client registered with web server")


def set_audio_sync_controller(controller: Any) -> None:
    """
    Set the global AudioSyncController instance.

    This should be called from main.py after initializing the AudioSyncController.

    Args:
        controller: Initialized AudioSyncController instance
    """
    global _audio_sync_controller
    _audio_sync_controller = controller
    logger.info("AudioSyncController registered with web server")


def set_speech_controller(controller: Any) -> None:
    """
    Set the global SpeechController instance.

    This should be called from main.py after initializing the SpeechController.

    Args:
        controller: Initialized SpeechController instance
    """
    global _speech_controller
    _speech_controller = controller
    logger.info("SpeechController registered with web server")


def set_settings(settings: Any) -> None:
    """
    Set the global Settings instance.

    This should be called from main.py after loading settings.

    Args:
        settings: Settings instance
    """
    global _settings
    _settings = settings
    logger.info("Settings registered with web server")


def set_announcer(announcer: Any) -> None:
    """
    Set the global Announcer instance.

    This should be called from main.py after initializing the Announcer.

    Args:
        announcer: Initialized Announcer instance
    """
    global _announcer
    _announcer = announcer
    logger.info("Announcer registered with web server")


# TTS API Endpoints


@app.post("/api/tts/speak")
async def tts_speak(request: dict[str, str]) -> dict[str, Any]:
    """
    Synthesize and speak text.

    Args:
        request: Dictionary with 'text' key

    Returns:
        Success or error response
    """
    if _speech_controller is None:
        raise HTTPException(status_code=503, detail="Speech controller not initialized")

    try:
        text = request.get("text", "").strip()
        if not text:
            raise HTTPException(status_code=400, detail="Text is required")

        if len(text) > 500:
            raise HTTPException(
                status_code=400, detail="Text too long (max 500 characters)"
            )

        # Check if already speaking
        if _speech_controller.is_speaking():
            raise HTTPException(
                status_code=429, detail="Already speaking, please wait"
            )

        # Start speech
        success = _speech_controller.speak(text)
        if success:
            return {
                "status": "success",
                "message": "Speech started",
                "text": text,
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to start speech")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in TTS speak: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/tts/stop")
async def tts_stop() -> dict[str, str]:
    """
    Stop current speech playback.

    Returns:
        Success response
    """
    if _speech_controller is None:
        raise HTTPException(status_code=503, detail="Speech controller not initialized")

    try:
        success = _speech_controller.stop()
        if success:
            return {"status": "success", "message": "Speech stopped"}
        else:
            return {"status": "success", "message": "Not currently speaking"}

    except Exception as e:
        logger.error(f"Error stopping TTS: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/tts/status")
async def tts_status() -> dict[str, Any]:
    """
    Get TTS status.

    Returns:
        Dictionary with TTS status information
    """
    try:
        state = get_state()
        snapshot = state.get_snapshot()
        return snapshot["tts"]
    except Exception as e:
        logger.error(f"Error getting TTS status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/audio/devices")
async def get_audio_devices() -> dict[str, Any]:
    """
    Get list of available audio output devices.

    Returns:
        Dictionary with devices list
    """
    if _speech_controller is None:
        raise HTTPException(status_code=503, detail="Speech controller not initialized")

    try:
        devices = _speech_controller.list_audio_devices()
        return {"devices": devices}
    except Exception as e:
        logger.error(f"Error listing audio devices: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/audio/device")
async def set_audio_device(request: dict[str, Any]) -> dict[str, str]:
    """
    Set audio output device.

    Args:
        request: Dictionary with 'device_index' key

    Returns:
        Success response
    """
    if _speech_controller is None:
        raise HTTPException(status_code=503, detail="Speech controller not initialized")

    try:
        device_index = request.get("device_index", -1)
        device_name = request.get("device_name", "")

        if not isinstance(device_index, int):
            raise HTTPException(status_code=400, detail="device_index must be an integer")

        success = _speech_controller.set_audio_device(device_index, device_name)
        if success:
            return {
                "status": "success",
                "message": f"Audio device set to: {device_name or 'Default'}",
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to set audio device")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting audio device: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/tts/jaw-sync")
async def set_tts_jaw_sync(request: dict[str, Any]) -> dict[str, str]:
    """
    Configure TTS jaw synchronization.

    Args:
        request: Dictionary with optional keys:
            - enabled: bool
            - sensitivity: float (0.5-2.0)

    Returns:
        Success response
    """
    if _speech_controller is None:
        raise HTTPException(status_code=503, detail="Speech controller not initialized")

    try:
        if "enabled" in request:
            enabled = request["enabled"]
            if not isinstance(enabled, bool):
                raise HTTPException(status_code=400, detail="enabled must be boolean")
            _speech_controller.set_jaw_sync_enabled(enabled)

        if "sensitivity" in request:
            sensitivity = float(request["sensitivity"])
            if not 0.5 <= sensitivity <= 2.0:
                raise HTTPException(
                    status_code=400, detail="sensitivity must be between 0.5 and 2.0"
                )
            _speech_controller.set_jaw_sync_sensitivity(sensitivity)

        return {"status": "success", "message": "TTS jaw sync configuration updated"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting TTS jaw sync: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/tts/effects")
async def get_tts_effects() -> dict[str, Any]:
    """
    Get current TTS audio effect settings.

    Returns:
        Dictionary with current effect settings
    """
    if _speech_controller is None:
        raise HTTPException(status_code=503, detail="Speech controller not initialized")

    try:
        # Get effect settings from speech controller's piper client
        piper_client = getattr(_speech_controller, "piper", None)
        if piper_client is None:
            raise HTTPException(status_code=503, detail="TTS client not available")

        effect_settings = piper_client.get_effect_settings()

        if effect_settings is None:
            return {
                "enabled": False,
                "pitch_shift": 0.0,
                "speed_factor": 1.0,
                "reverb_amount": 0.0,
                "distortion": 0.0,
            }

        return {
            "enabled": True,
            "pitch_shift": effect_settings.pitch_shift,
            "speed_factor": effect_settings.speed_factor,
            "reverb_amount": effect_settings.reverb_amount,
            "distortion": effect_settings.distortion,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting TTS effects: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/tts/effects")
async def set_tts_effects(request: dict[str, Any]) -> dict[str, str]:
    """
    Update TTS audio effect settings.

    Args:
        request: Dictionary with optional keys:
            - enabled: bool (enable/disable effects)
            - preset: str (preset name: normal, deep_voice, ghost, robot, demon)
            - pitch_shift: float (-12 to 12 semitones)
            - speed_factor: float (0.5 to 1.5)
            - reverb_amount: float (0 to 1)
            - distortion: float (0 to 1)

    Returns:
        Success response
    """
    if _speech_controller is None:
        raise HTTPException(status_code=503, detail="Speech controller not initialized")

    try:
        from dj_bones.tts.audio_effects import (
            AudioEffectSettings,
            EffectPreset,
        )

        # Get piper client
        piper_client = getattr(_speech_controller, "piper", None)
        if piper_client is None:
            raise HTTPException(status_code=503, detail="TTS client not available")

        # Check if disabling effects
        if "enabled" in request and not request["enabled"]:
            piper_client.set_effect_settings(None)
            return {"status": "success", "message": "Audio effects disabled"}

        # Check for preset
        if "preset" in request:
            preset_name = request["preset"]
            try:
                preset = EffectPreset(preset_name)
                settings = AudioEffectSettings.from_preset(preset)
                piper_client.set_effect_settings(settings)
                return {
                    "status": "success",
                    "message": f"Audio effects set to preset: {preset_name}",
                }
            except ValueError as e:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Invalid preset: {preset_name}. "
                        "Must be one of: normal, deep_voice, ghost, robot, demon"
                    ),
                ) from e

        # Get current settings or create new ones
        current_settings = piper_client.get_effect_settings()
        if current_settings is None:
            # Start with demon preset as default
            settings = AudioEffectSettings.from_preset(EffectPreset.DEMON)
        else:
            settings = current_settings

        # Update individual parameters
        if "pitch_shift" in request:
            settings.pitch_shift = float(request["pitch_shift"])

        if "speed_factor" in request:
            settings.speed_factor = float(request["speed_factor"])

        if "reverb_amount" in request:
            settings.reverb_amount = float(request["reverb_amount"])

        if "distortion" in request:
            settings.distortion = float(request["distortion"])

        # Validate settings
        errors = settings.validate()
        if errors:
            raise HTTPException(
                status_code=400, detail=f"Invalid settings: {', '.join(errors)}"
            )

        # Apply settings
        piper_client.set_effect_settings(settings)

        return {"status": "success", "message": "Audio effects updated"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error setting TTS effects: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.get("/api/tts/effects/presets")
async def get_tts_effect_presets() -> dict[str, Any]:
    """
    Get list of available effect presets.

    Returns:
        Dictionary with preset names and their settings
    """
    try:
        from dj_bones.tts.audio_effects import (
            AudioEffectSettings,
            EffectPreset,
        )

        presets = {}
        for preset in EffectPreset:
            settings = AudioEffectSettings.from_preset(preset)
            presets[preset.value] = {
                "pitch_shift": settings.pitch_shift,
                "speed_factor": settings.speed_factor,
                "reverb_amount": settings.reverb_amount,
                "distortion": settings.distortion,
            }

        return {"presets": presets}

    except Exception as e:
        logger.error(f"Error getting effect presets: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


# Settings Persistence API Endpoints


@app.get("/api/settings")
async def get_settings() -> dict[str, Any]:
    """
    Get all current application settings.

    Returns:
        Dictionary with current settings (runtime and persisted)
    """
    if _settings is None:
        raise HTTPException(status_code=503, detail="Settings not initialized")

    try:
        # Get current runtime settings
        runtime_settings = {
            "jaw": {
                "channel": _settings.jaw.channel,
                "closed_angle": _settings.jaw.closed_angle,
                "open_angle": _settings.jaw.open_angle,
                "sync_mode": _settings.jaw.sync_mode,
                "latency_compensation_ms": _settings.jaw.latency_compensation_ms,
            },
            "tts": {
                "audio_device_name": _settings.tts.audio_device_name,
                "audio_device_index": _settings.tts.audio_device_index,
                "jaw_sync_enabled": _settings.tts.jaw_sync_enabled,
                "jaw_sync_sensitivity": _settings.tts.jaw_sync_sensitivity,
                "jaw_sync_smoothing": _settings.tts.jaw_sync_smoothing,
                "jaw_sync_threshold": _settings.tts.jaw_sync_threshold,
                "enable_effects": _settings.tts.enable_effects,
                "effect_preset": _settings.tts.effect_preset,
                "pitch_shift": _settings.tts.pitch_shift,
                "speed_factor": _settings.tts.speed_factor,
                "reverb_amount": _settings.tts.reverb_amount,
                "distortion": _settings.tts.distortion,
            },
        }

        # Get persisted settings if available
        persisted = _settings.get_current_persistent_settings()
        persisted_settings = None
        if persisted:
            persisted_settings = {
                "version": persisted.version,
                "last_updated": persisted.last_updated,
            }

        return {
            "status": "success",
            "runtime_settings": runtime_settings,
            "persisted_settings": persisted_settings,
            "persistence_available": _settings.persistence is not None,
        }

    except Exception as e:
        logger.error(f"Error getting settings: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/settings/save")
async def save_settings() -> dict[str, str]:
    """
    Manually save current settings to disk.

    Returns:
        Success message
    """
    if _settings is None:
        raise HTTPException(status_code=503, detail="Settings not initialized")

    try:
        success = _settings.save_current_settings()
        if success:
            return {
                "status": "success",
                "message": "Settings saved to disk",
                "file_path": str(_settings.persistence.settings_file),
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to save settings")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving settings: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/settings/reset")
async def reset_settings() -> dict[str, str]:
    """
    Reset settings to defaults (deletes persisted settings file).

    Returns:
        Success message
    """
    if _settings is None:
        raise HTTPException(status_code=503, detail="Settings not initialized")

    try:
        success = _settings.reset_to_defaults()
        if success:
            return {
                "status": "success",
                "message": "Settings reset to defaults. Restart application to apply.",
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to reset settings")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting settings: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/settings/backup")
async def backup_settings() -> dict[str, str]:
    """
    Create a backup of current settings.

    Returns:
        Success message with backup file path
    """
    if _settings is None:
        raise HTTPException(status_code=503, detail="Settings not initialized")

    if not _settings.persistence:
        raise HTTPException(status_code=503, detail="Persistence not available")

    try:
        backup_path = _settings.persistence.create_backup()
        if backup_path:
            return {
                "status": "success",
                "message": "Settings backup created",
                "backup_path": str(backup_path),
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to create backup")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating backup: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


# Bluetooth API Endpoints


@app.get("/api/bluetooth/status")
async def get_bluetooth_status() -> dict[str, Any]:
    """
    Get current Bluetooth speaker status.

    Returns:
        Dictionary with Bluetooth device status:
        {
            "available": bool,
            "connected": bool,
            "device_name": str or None,
            "device_mac": str or None,
            "battery_level": int or None,
            "is_audio_sink": bool,
            "error": str or None
        }
    """
    try:
        state = get_state()
        snapshot = state.get_snapshot()
        return snapshot["bluetooth"]
    except Exception as e:
        logger.error(f"Error getting Bluetooth status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/bluetooth/reconnect")
async def bluetooth_reconnect(request: dict[str, Any] = None) -> dict[str, str]:
    """
    Reconnect to Bluetooth speaker.

    Args:
        request: Optional dictionary with 'mac_address' key.
                If not provided, reconnects to last known device.

    Returns:
        Success or error message
    """
    if _bluetooth_manager is None:
        raise HTTPException(status_code=503, detail="Bluetooth manager not initialized")

    try:
        # Get MAC address from request if provided
        mac_address = None
        if request:
            mac_address = request.get("mac_address")

        # Attempt reconnection
        success = _bluetooth_manager.reconnect(mac_address)

        if success:
            # Update state immediately after successful reconnection
            status = _bluetooth_manager.get_status()
            state = get_state()
            state.update_bluetooth(
                available=status["available"],
                connected=status["connected"],
                device_name=status["device_name"],
                device_mac=status["device_mac"],
                battery_level=status["battery_level"],
                is_audio_sink=status["is_audio_sink"],
                error=status["error"],
            )

            return {
                "status": "success",
                "message": f"Reconnected to {status.get('device_name', 'device')}",
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to reconnect to device")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reconnecting Bluetooth: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/api/bluetooth/disconnect")
async def bluetooth_disconnect(request: dict[str, Any] = None) -> dict[str, str]:
    """
    Disconnect from Bluetooth speaker.

    Args:
        request: Optional dictionary with 'mac_address' key.
                If not provided, disconnects from last known device.

    Returns:
        Success or error message
    """
    if _bluetooth_manager is None:
        raise HTTPException(status_code=503, detail="Bluetooth manager not initialized")

    try:
        # Get MAC address from request if provided
        mac_address = None
        if request:
            mac_address = request.get("mac_address")

        # Attempt disconnection
        success = _bluetooth_manager.disconnect(mac_address)

        if success:
            # Update state immediately after successful disconnection
            status = _bluetooth_manager.get_status()
            state = get_state()
            state.update_bluetooth(
                available=status["available"],
                connected=status["connected"],
                device_name=status["device_name"],
                device_mac=status["device_mac"],
                battery_level=status["battery_level"],
                is_audio_sink=status["is_audio_sink"],
                error=status["error"],
            )

            return {"status": "success", "message": "Disconnected from device"}
        else:
            raise HTTPException(status_code=500, detail="Failed to disconnect from device")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error disconnecting Bluetooth: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e)) from e


def set_bluetooth_manager(manager: Any) -> None:
    """
    Set the global BluetoothManager instance.

    This should be called from main.py after initializing the BluetoothManager.

    Args:
        manager: Initialized BluetoothManager instance
    """
    global _bluetooth_manager
    _bluetooth_manager = manager
    logger.info("BluetoothManager registered with web server")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="info")
