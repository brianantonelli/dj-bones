"""Main entry point for DJ Bones application."""

import logging
import signal
import sys
import threading
import time
from typing import Any, NoReturn

from dj_bones.announcer import Announcer
from dj_bones.audio.sync import AudioSyncController
from dj_bones.bluetooth.manager import BluetoothManager
from dj_bones.config.settings import Settings
from dj_bones.servo.controller import ServoController
from dj_bones.spotify.client import SpotifyClient
from dj_bones.state import get_state
from dj_bones.tts.piper_client import PiperClient
from dj_bones.tts.speech_controller import SpeechController


def setup_logging(level: int = logging.INFO) -> None:
    """Configure application logging."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("dj_bones.log"),
        ],
    )


def start_web_server(host: str = "0.0.0.0", port: int = 8080) -> None:
    """
    Start the web server in a separate thread.

    Args:
        host: Host to bind to (default: 0.0.0.0 for all interfaces)
        port: Port to bind to (default: 8080)
    """
    import uvicorn

    from dj_bones.web.server import app

    logger = logging.getLogger(__name__)
    logger.info(f"Starting web server on {host}:{port}")

    # Run uvicorn in this thread
    uvicorn.run(app, host=host, port=port, log_level="warning")


def update_state_loop(
    spotify_client: SpotifyClient,
    servo_controller: ServoController,
    bluetooth_manager: BluetoothManager,
    announcer: Announcer | None = None,
    interval: float = 2.0,
) -> None:
    """
    Background thread to periodically update shared state.

    Args:
        spotify_client: Initialized Spotify client
        servo_controller: Initialized servo controller
        bluetooth_manager: Initialized Bluetooth manager
        announcer: Optional announcer for track change announcements
        interval: Update interval in seconds
    """
    logger = logging.getLogger(__name__)
    state = get_state()

    logger.info("State update loop started")
    is_first_update = True

    while True:
        try:
            # Update Spotify devices
            devices = spotify_client.get_devices()
            state.update_devices(devices)

            # Update current playback
            playback = spotify_client.get_current_playback()
            if playback and playback.get("item"):
                track = playback["item"]
                track_id = track.get("id")
                track_name = track.get("name")
                artists = ", ".join([a["name"] for a in track.get("artists", [])])
                album_images = track.get("album", {}).get("images", [])
                album_art_url = album_images[0]["url"] if album_images else None
                is_playing = playback.get("is_playing", False)

                state.update_playback(
                    is_playing=is_playing,
                    track_name=track_name,
                    artist=artists,
                    album=track.get("album", {}).get("name"),
                    album_art_url=album_art_url,
                    progress_ms=playback.get("progress_ms", 0),
                    duration_ms=track.get("duration_ms", 0),
                    device_name=playback.get("device", {}).get("name"),
                )

                # Check for announcements (track changes and startup)
                if announcer and is_playing:
                    announcer.check_and_announce(
                        track_id=track_id,
                        track_name=track_name,
                        artist=artists,
                        is_startup=is_first_update,
                    )
            else:
                # Clear playback if nothing is playing
                state.update_playback()

            # Update Bluetooth status (every 5 seconds to reduce overhead)
            # Only update on intervals divisible by 5 seconds
            if int(time.time()) % 5 == 0:
                bt_status = bluetooth_manager.get_status()
                state.update_bluetooth(
                    available=bt_status["available"],
                    connected=bt_status["connected"],
                    device_name=bt_status["device_name"],
                    device_mac=bt_status["device_mac"],
                    battery_level=bt_status["battery_level"],
                    is_audio_sink=bt_status["is_audio_sink"],
                    error=bt_status["error"],
                )

            # Clear first update flag
            is_first_update = False

        except Exception as e:
            logger.error(f"Error updating state: {e}", exc_info=True)
            state.set_error(str(e))

        time.sleep(interval)


def audio_sync_loop(audio_sync: AudioSyncController, update_hz: int = 30) -> None:
    """
    Main audio synchronization loop.

    Args:
        audio_sync: Initialized audio sync controller
        update_hz: Update frequency in Hz (default 30Hz for smooth motion)
    """
    logger = logging.getLogger(__name__)
    logger.info(f"Audio sync loop started (update rate: {update_hz}Hz)")

    update_interval = 1.0 / update_hz

    while True:
        try:
            start_time = time.time()

            # Update audio sync and servo position
            audio_sync.update()

            # Sleep to maintain update rate
            elapsed = time.time() - start_time
            sleep_time = max(0, update_interval - elapsed)
            if sleep_time > 0:
                time.sleep(sleep_time)

        except Exception as e:
            logger.error(f"Error in audio sync loop: {e}", exc_info=True)
            time.sleep(1.0)  # Back off on error


def main() -> NoReturn:
    """
    Main application entry point.

    Initializes the servo controller and Spotify client,
    then starts the main control loop and web server.
    """
    setup_logging()
    logger = logging.getLogger(__name__)

    logger.info("Starting DJ Bones application...")

    # Global references for cleanup
    audio_sync_controller: AudioSyncController | None = None
    speech_controller: SpeechController | None = None

    def signal_handler(signum: int, frame: Any) -> None:
        """Handle shutdown signals gracefully."""
        logger.info("Shutdown signal received...")

        # Save settings before shutdown
        if hasattr(signal_handler, 'settings'):
            logger.info("Saving settings to disk...")
            try:
                signal_handler.settings.save_current_settings()
            except Exception as e:
                logger.error(f"Failed to save settings on shutdown: {e}")

        if audio_sync_controller:
            logger.info("Resetting audio sync controller...")
            audio_sync_controller.reset()
        if speech_controller:
            logger.info("Cleaning up speech controller...")
            speech_controller.cleanup()
        raise KeyboardInterrupt

    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        # Load configuration (including persisted settings)
        settings = Settings.load()
        logger.info("Configuration loaded successfully")

        # Store settings reference for signal handler
        signal_handler.settings = settings  # type: ignore

        # Register settings with web server
        from dj_bones.web.server import set_settings
        set_settings(settings)

        # Get shared state
        state = get_state()

        # Initialize servo controller
        servo_controller = ServoController(settings)
        logger.info("Servo controller initialized")
        state.set_servo_controller_ready(True)

        # Initialize Spotify client
        spotify_client = SpotifyClient(settings)
        logger.info("Spotify client initialized")
        state.set_spotify_connected(True)

        # Initialize Bluetooth manager
        bluetooth_manager = BluetoothManager(settings.bluetooth.device_mac)
        logger.info(f"Bluetooth manager initialized (device: {settings.bluetooth.device_mac or 'auto-detect'})")

        # Register clients with web server
        from dj_bones.web.server import (
            set_announcer,
            set_audio_sync_controller,
            set_bluetooth_manager,
            set_speech_controller,
            set_spotify_client,
        )

        set_spotify_client(spotify_client)
        set_bluetooth_manager(bluetooth_manager)

        # Initialize TTS components
        try:
            from dj_bones.tts.audio_effects import (
                AudioEffectSettings,
                EffectPreset,
            )

            # Initialize audio effects based on settings
            effect_settings = None
            if settings.tts.enable_effects:
                # Try to use preset if specified, otherwise use individual parameters
                if settings.tts.effect_preset:
                    try:
                        preset = EffectPreset(settings.tts.effect_preset)
                        effect_settings = AudioEffectSettings.from_preset(preset)
                        logger.info(
                            f"Audio effects enabled with preset: {settings.tts.effect_preset}"
                        )
                    except ValueError:
                        logger.warning(
                            f"Invalid preset '{settings.tts.effect_preset}', using custom settings"
                        )
                        effect_settings = None

                # Use custom settings if preset not specified or invalid
                if effect_settings is None:
                    effect_settings = AudioEffectSettings(
                        pitch_shift=settings.tts.pitch_shift,
                        speed_factor=settings.tts.speed_factor,
                        reverb_amount=settings.tts.reverb_amount,
                        distortion=settings.tts.distortion,
                    )
                    logger.info(
                        f"Audio effects enabled: pitch={settings.tts.pitch_shift}, "
                        f"speed={settings.tts.speed_factor}, reverb={settings.tts.reverb_amount}"
                    )
            else:
                logger.info("Audio effects disabled")

            piper_client = PiperClient(
                voice_model_path=settings.tts.voice_model_path,
                effect_settings=effect_settings,
            )
            speech_controller = SpeechController(
                piper_client=piper_client,
                servo_controller=servo_controller,
                settings=settings,
            )
            set_speech_controller(speech_controller)
            logger.info("Text-to-Speech system initialized")
        except Exception as e:
            logger.warning(f"Failed to initialize TTS (non-fatal): {e}")
            speech_controller = None

        # Initialize announcer (only if TTS is available)
        announcer: Announcer | None = None
        if speech_controller and settings.announcements.enabled:
            try:
                announcer = Announcer(
                    spotify_client=spotify_client,
                    speech_controller=speech_controller,
                    enabled=settings.announcements.enabled,
                    startup_enabled=settings.announcements.startup_enabled,
                    min_interval_seconds=settings.announcements.min_interval_seconds,
                )
                # Register announcer with web server
                set_announcer(announcer)
                logger.info(
                    f"Announcer initialized: enabled={settings.announcements.enabled}, "
                    f"startup={settings.announcements.startup_enabled}"
                )
            except Exception as e:
                logger.warning(f"Failed to initialize announcer (non-fatal): {e}")
                announcer = None
        elif not speech_controller:
            logger.info("Announcer disabled (TTS not available)")
        else:
            logger.info("Announcer disabled by configuration")

        # Check available devices
        devices = spotify_client.get_devices()
        if devices:
            logger.info(f"Found {len(devices)} Spotify device(s):")
            for device in devices:
                status = "ACTIVE" if device.get("is_active") else "available"
                device_type = device.get("type", "unknown")
                device_name = device.get("name", "Unknown")
                logger.info(f"  [{status}] {device_name} ({device_type})")

            # Show currently playing info if any
            active_device = spotify_client.get_active_device()
            if active_device:
                playback = spotify_client.get_current_playback()
                if playback and playback.get("item"):
                    track = playback["item"]
                    artist = ", ".join([a["name"] for a in track.get("artists", [])])
                    logger.info(f"Currently playing: {track.get('name')} by {artist}")
                else:
                    logger.info("Device active but nothing is currently playing")
            else:
                logger.info("No active device - start playback on a device to begin")
        else:
            logger.warning(
                "No Spotify devices found - make sure Spotify is open on at least one device"
            )

        # Start web server in a separate thread
        web_server_thread = threading.Thread(
            target=start_web_server, kwargs={"host": "0.0.0.0", "port": 8080}, daemon=True
        )
        web_server_thread.start()
        logger.info("Web server thread started - access at http://localhost:8080")

        # Start state update thread (with announcer if available)
        state_update_thread = threading.Thread(
            target=update_state_loop,
            args=(spotify_client, servo_controller, bluetooth_manager, announcer),
            kwargs={"interval": 2.0},
            daemon=True,
        )
        state_update_thread.start()
        logger.info("State update thread started")

        # Initialize audio sync controller
        audio_sync_controller = AudioSyncController(
            spotify_client=spotify_client,
            servo_controller=servo_controller,
            settings=settings,
        )
        logger.info("Audio sync controller initialized")

        # Register audio sync controller with web server
        set_audio_sync_controller(audio_sync_controller)

        # Start audio sync loop in a separate thread
        audio_sync_thread = threading.Thread(
            target=audio_sync_loop,
            args=(audio_sync_controller,),
            kwargs={"update_hz": 30},
            daemon=True,
        )
        audio_sync_thread.start()
        logger.info("Audio sync thread started")

        logger.info("")
        logger.info("=" * 70)
        logger.info("DJ BONES IS READY!")
        logger.info("=" * 70)
        logger.info("")
        logger.info("Features:")
        logger.info("  - Jaw servo synchronized to music")
        logger.info(f"  - Sync mode: {settings.jaw.sync_mode}")
        logger.info(f"  - Jaw servo channel: {settings.jaw.channel}")
        logger.info(
            f"  - Jaw angles: {settings.jaw.closed_angle} (closed) "
            f"to {settings.jaw.open_angle} (open)"
        )
        if speech_controller:
            logger.info("  - Text-to-Speech with jaw sync")
            logger.info("  - TTS voice: en_US-lessac-medium")
        if announcer:
            logger.info("  - Automatic spooky announcements")
            logger.info(f"    - Startup announcements: {settings.announcements.startup_enabled}")
            logger.info(f"    - Min interval: {settings.announcements.min_interval_seconds}s")
        logger.info("")
        logger.info("Web interface: http://localhost:8080")
        logger.info("")
        logger.info("Start playing music on Spotify and watch DJ Bones come to life!")
        if speech_controller:
            logger.info("Use the Text-to-Speech tab to make DJ Bones talk!")
        if announcer:
            logger.info("DJ Bones will announce track changes with spooky phrases!")
        logger.info("Press Ctrl+C to exit")
        logger.info("")

        # Keep the application running
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        logger.info("Shutting down DJ Bones...")
        # Settings are already saved by signal handler
        if audio_sync_controller:
            audio_sync_controller.reset()
        if speech_controller:
            speech_controller.cleanup()
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        # Try to save settings on fatal error
        try:
            if 'settings' in locals():
                logger.info("Attempting to save settings before exit...")
                settings.save_current_settings()
        except Exception as save_error:
            logger.error(f"Failed to save settings on fatal error: {save_error}")

        if audio_sync_controller:
            audio_sync_controller.reset()
        if speech_controller:
            speech_controller.cleanup()
        sys.exit(1)
    finally:
        logger.info("Cleanup complete")


if __name__ == "__main__":
    main()
