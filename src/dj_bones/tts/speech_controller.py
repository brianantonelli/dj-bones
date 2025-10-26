"""Speech controller for coordinating TTS synthesis, playback, and jaw sync."""

import logging
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

import pygame

from dj_bones.config.settings import Settings
from dj_bones.servo.controller import ServoController
from dj_bones.state import get_state
from dj_bones.tts.audio_analyzer import AudioAnalyzer
from dj_bones.tts.piper_client import PiperClient


class SpeechController:
    """
    Controller for text-to-speech with synchronized jaw movements.

    Coordinates Piper TTS synthesis, pygame audio playback, and real-time
    jaw servo control based on audio amplitude analysis.
    """

    def __init__(
        self,
        piper_client: PiperClient,
        servo_controller: ServoController,
        settings: Settings,
    ) -> None:
        """
        Initialize the speech controller.

        Args:
            piper_client: Initialized Piper TTS client
            servo_controller: Initialized servo controller
            settings: Application settings
        """
        self.logger = logging.getLogger(__name__)
        self.piper = piper_client
        self.servo = servo_controller
        self.settings = settings

        # Jaw servo configuration
        self.jaw_channel = settings.jaw.channel
        self.jaw_closed_angle = settings.jaw.closed_angle
        self.jaw_open_angle = settings.jaw.open_angle

        # TTS configuration
        self.jaw_sync_enabled = settings.tts.jaw_sync_enabled
        self.jaw_sync_sensitivity = settings.tts.jaw_sync_sensitivity
        self.jaw_sync_smoothing = settings.tts.jaw_sync_smoothing
        self.jaw_sync_threshold = settings.tts.jaw_sync_threshold

        # Audio analyzer
        self.audio_analyzer = AudioAnalyzer(
            chunk_size_ms=20,
            smoothing_factor=self.jaw_sync_smoothing,
            threshold=self.jaw_sync_threshold,
        )

        # Initialize pygame mixer
        self._initialize_pygame()

        # State
        self._lock = threading.RLock()
        self._is_speaking = False
        self._current_text: Optional[str] = None
        self._stop_requested = False
        self._playback_thread: Optional[threading.Thread] = None

        # Audio device
        self._current_device_index = settings.tts.audio_device_index
        self._current_device_name = settings.tts.audio_device_name

        self.logger.info(
            f"SpeechController initialized: jaw_sync={self.jaw_sync_enabled}, "
            f"sensitivity={self.jaw_sync_sensitivity}, device={self._current_device_name or 'default'}"
        )

    def _initialize_pygame(self) -> None:
        """
        Initialize pygame mixer for audio playback.

        Raises:
            RuntimeError: If pygame initialization fails
        """
        try:
            # Set SDL to use PulseAudio (fixes Raspberry Pi Bluetooth audio issues)
            import os
            os.environ['SDL_AUDIODRIVER'] = 'pulseaudio'

            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.logger.info("Pygame mixer initialized successfully")
        except pygame.error as e:
            self.logger.error(f"Failed to initialize pygame mixer: {e}")
            raise RuntimeError(f"Pygame mixer initialization failed: {e}") from e

    def speak(self, text: str) -> bool:
        """
        Synthesize and speak text with jaw synchronization.

        This method is non-blocking - it starts playback in a background thread.

        Args:
            text: Text to speak

        Returns:
            True if speech started successfully, False otherwise
        """
        if not text.strip():
            self.logger.warning("Empty text provided, ignoring")
            return False

        with self._lock:
            # Check if already speaking
            if self._is_speaking:
                self.logger.warning("Already speaking, rejecting new request")
                return False

            # Set state
            self._is_speaking = True
            self._current_text = text
            self._stop_requested = False

            # Update shared state
            state = get_state()
            state.update_tts(
                is_speaking=True,
                current_text=text,
                progress_percent=0.0,
                jaw_sync_enabled=self.jaw_sync_enabled,
            )

        # Start playback in background thread
        self._playback_thread = threading.Thread(
            target=self._speak_thread, args=(text,), daemon=True
        )
        self._playback_thread.start()

        return True

    def _speak_thread(self, text: str) -> None:
        """
        Background thread for TTS synthesis and playback.

        Args:
            text: Text to synthesize and speak
        """
        temp_wav_path: Optional[Path] = None

        try:
            # Create temporary WAV file
            with tempfile.NamedTemporaryFile(
                suffix=".wav", delete=False
            ) as tmp_file:
                temp_wav_path = Path(tmp_file.name)

            # Synthesize speech
            self.logger.info(f"Synthesizing: '{text[:100]}...'")
            state = get_state()
            state.update_tts(progress_percent=10.0)

            self.piper.synthesize_to_file(text, temp_wav_path)

            if self._stop_requested:
                self.logger.info("Speech synthesis stopped")
                return

            state.update_tts(progress_percent=20.0)

            # Load and play audio with jaw sync
            self._play_with_jaw_sync(temp_wav_path)

        except Exception as e:
            self.logger.error(f"Speech error: {e}", exc_info=True)
            state = get_state()
            state.set_error(f"TTS error: {e}")

        finally:
            # Cleanup
            if temp_wav_path and temp_wav_path.exists():
                try:
                    temp_wav_path.unlink()
                except Exception as e:
                    self.logger.warning(f"Failed to delete temp file: {e}")

            # Reset state
            with self._lock:
                self._is_speaking = False
                self._current_text = None

            # Close jaw
            self._set_jaw_closed()

            # Update shared state
            state = get_state()
            state.update_tts(
                is_speaking=False,
                current_text=None,
                progress_percent=0.0,
            )

            self.logger.info("Speech complete")

    def _play_with_jaw_sync(self, wav_path: Path) -> None:
        """
        Play WAV file with synchronized jaw movements.

        Args:
            wav_path: Path to WAV file to play
        """
        try:
            # Load sound
            sound = pygame.mixer.Sound(str(wav_path))
            duration_seconds = sound.get_length()

            self.logger.info(
                f"Playing audio: {duration_seconds:.2f}s, "
                f"jaw_sync={self.jaw_sync_enabled}"
            )

            if self.jaw_sync_enabled:
                # Play with jaw sync
                self._play_with_analysis(wav_path, sound, duration_seconds)
            else:
                # Play without jaw sync
                self._play_without_sync(sound, duration_seconds)

        except pygame.error as e:
            self.logger.error(f"Pygame playback error: {e}")
            raise RuntimeError(f"Audio playback failed: {e}") from e

    def _play_with_analysis(
        self, wav_path: Path, sound: pygame.mixer.Sound, duration_seconds: float
    ) -> None:
        """
        Play sound with real-time jaw synchronization.

        Args:
            wav_path: Path to WAV file
            sound: Pygame sound object
            duration_seconds: Duration of audio in seconds
        """
        # Start audio playback
        sound.play()
        playback_start = time.time()

        # Analyze audio and sync jaw in real-time
        analyzer = self.audio_analyzer.analyze_wav_file(wav_path)
        chunk_duration = self.audio_analyzer.chunk_size_ms / 1000.0

        state = get_state()
        chunk_count = 0
        total_chunks = int(duration_seconds / chunk_duration)

        try:
            for amplitude in analyzer:
                if self._stop_requested:
                    sound.stop()
                    break

                # Calculate jaw angle
                target_angle = self.audio_analyzer.calculate_jaw_angle(
                    amplitude,
                    self.jaw_closed_angle,
                    self.jaw_open_angle,
                    self.jaw_sync_sensitivity,
                )

                # Update jaw servo
                try:
                    self.servo.set_angle(self.jaw_channel, target_angle)
                except Exception as e:
                    self.logger.warning(f"Failed to set jaw angle: {e}")

                # Update progress
                chunk_count += 1
                if chunk_count % 10 == 0:  # Update every 10 chunks
                    progress = min(
                        100.0, 20.0 + (chunk_count / total_chunks) * 80.0
                    )
                    state.update_tts(progress_percent=progress)

                # Sync timing with audio playback
                expected_time = playback_start + (chunk_count * chunk_duration)
                current_time = time.time()
                sleep_time = expected_time - current_time

                if sleep_time > 0:
                    time.sleep(sleep_time)
                elif sleep_time < -0.1:
                    # We're falling behind, log warning
                    self.logger.warning(
                        f"Jaw sync falling behind by {-sleep_time:.3f}s"
                    )

        finally:
            # Ensure sound stops
            if pygame.mixer.get_busy():
                sound.stop()

    def _play_without_sync(
        self, sound: pygame.mixer.Sound, duration_seconds: float
    ) -> None:
        """
        Play sound without jaw synchronization.

        Args:
            sound: Pygame sound object
            duration_seconds: Duration of audio in seconds
        """
        # Start playback
        sound.play()

        # Wait for completion with progress updates
        state = get_state()
        start_time = time.time()

        while pygame.mixer.get_busy():
            if self._stop_requested:
                sound.stop()
                break

            # Update progress
            elapsed = time.time() - start_time
            progress = min(100.0, 20.0 + (elapsed / duration_seconds) * 80.0)
            state.update_tts(progress_percent=progress)

            time.sleep(0.1)

    def stop(self) -> bool:
        """
        Stop current speech playback.

        Returns:
            True if stopped successfully, False if not speaking
        """
        with self._lock:
            if not self._is_speaking:
                return False

            self.logger.info("Stopping speech")
            self._stop_requested = True

            # Stop pygame playback
            try:
                pygame.mixer.stop()
            except Exception as e:
                self.logger.warning(f"Error stopping pygame: {e}")

        # Wait for playback thread to finish (with timeout)
        if self._playback_thread and self._playback_thread.is_alive():
            self._playback_thread.join(timeout=2.0)

        return True

    def _set_jaw_closed(self) -> None:
        """Set jaw to closed position."""
        try:
            self.servo.set_angle(self.jaw_channel, self.jaw_closed_angle)
        except Exception as e:
            self.logger.warning(f"Failed to close jaw: {e}")

    def is_speaking(self) -> bool:
        """
        Check if currently speaking.

        Returns:
            True if speaking, False otherwise
        """
        with self._lock:
            return self._is_speaking

    def get_current_text(self) -> Optional[str]:
        """
        Get currently spoken text.

        Returns:
            Current text or None if not speaking
        """
        with self._lock:
            return self._current_text

    def set_jaw_sync_enabled(self, enabled: bool) -> None:
        """
        Enable or disable jaw synchronization.

        Args:
            enabled: Whether to enable jaw sync
        """
        with self._lock:
            self.jaw_sync_enabled = enabled
            self.logger.info(f"Jaw sync {'enabled' if enabled else 'disabled'}")

            state = get_state()
            state.update_tts(jaw_sync_enabled=enabled)

    def set_jaw_sync_sensitivity(self, sensitivity: float) -> None:
        """
        Set jaw sync sensitivity.

        Args:
            sensitivity: Sensitivity multiplier (0.5-2.0)
        """
        sensitivity = max(0.5, min(2.0, sensitivity))
        with self._lock:
            self.jaw_sync_sensitivity = sensitivity
            self.logger.info(f"Jaw sync sensitivity set to {sensitivity:.2f}")

    def set_audio_device(self, device_index: int, device_name: str = "") -> bool:
        """
        Set audio output device.

        Args:
            device_index: Device index (-1 for default)
            device_name: Device name (for display)

        Returns:
            True if device set successfully
        """
        try:
            # Reinitialize pygame mixer with new device
            pygame.mixer.quit()

            if device_index >= 0:
                # Note: pygame doesn't directly support device selection
                # This would require SDL2 environment variables or pyaudio
                self.logger.warning(
                    "Pygame mixer doesn't support device selection directly. "
                    "Using default device."
                )

            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)

            with self._lock:
                self._current_device_index = device_index
                self._current_device_name = device_name

            state = get_state()
            state.update_tts(audio_device=device_name or "Default")

            self.logger.info(f"Audio device set: {device_name or 'Default'}")
            return True

        except Exception as e:
            self.logger.error(f"Failed to set audio device: {e}")
            return False

    @staticmethod
    def list_audio_devices() -> list[dict[str, any]]:
        """
        List available audio output devices.

        Returns:
            List of device dictionaries with 'index' and 'name' keys
        """
        # Note: pygame doesn't provide device enumeration
        # For full device support, would need pyaudio or SDL2
        return [
            {"index": -1, "name": "Default Device", "is_default": True}
        ]

    def cleanup(self) -> None:
        """Cleanup resources and stop playback."""
        self.logger.info("Cleaning up SpeechController")
        self.stop()
        self._set_jaw_closed()

        try:
            pygame.mixer.quit()
        except Exception as e:
            self.logger.warning(f"Error quitting pygame mixer: {e}")
