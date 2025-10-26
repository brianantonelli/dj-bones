"""Piper TTS client for text-to-speech synthesis."""

import logging
import subprocess
from pathlib import Path
from typing import Optional

import requests

from dj_bones.tts.audio_effects import AudioEffectSettings, AudioEffectsProcessor


class PiperClient:
    """
    Client for Piper TTS (Text-to-Speech) synthesis.

    Automatically downloads voice models from HuggingFace and synthesizes
    speech using the Piper command-line tool.
    """

    VOICE_MODEL_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx"
    VOICE_CONFIG_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json"

    def __init__(
        self,
        voice_model_path: Path,
        effect_settings: Optional[AudioEffectSettings] = None,
    ) -> None:
        """
        Initialize the Piper TTS client.

        Args:
            voice_model_path: Directory to store voice model files
            effect_settings: Optional audio effect settings to apply
        """
        self.logger = logging.getLogger(__name__)
        self.voice_model_path = voice_model_path
        self.model_file = voice_model_path / "en_US-lessac-medium.onnx"
        self.config_file = voice_model_path / "en_US-lessac-medium.onnx.json"

        # Audio effects
        self.effect_settings = effect_settings
        self.effects_processor = AudioEffectsProcessor()

        # Ensure model directory exists
        self.voice_model_path.mkdir(parents=True, exist_ok=True)

        # Check if piper is installed
        self._check_piper_installation()

        # Download voice model if not present
        if not self._is_model_downloaded():
            self.logger.info("Voice model not found, downloading...")
            self._download_voice_model()

    def _check_piper_installation(self) -> None:
        """
        Check if piper-tts is installed and available.

        Raises:
            RuntimeError: If piper is not installed
        """
        try:
            result = subprocess.run(
                ["uv", "run", "piper", "--help"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                self.logger.info("Piper TTS found via uv")
            else:
                raise RuntimeError("Piper command failed")
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            self.logger.error(
                "Piper TTS not found. Install with: uv pip install piper-tts"
            )
            raise RuntimeError(
                "Piper TTS not installed. Run: uv pip install piper-tts"
            ) from e

    def _is_model_downloaded(self) -> bool:
        """
        Check if voice model files are already downloaded.

        Returns:
            True if both model and config files exist
        """
        return self.model_file.exists() and self.config_file.exists()

    def _download_voice_model(self) -> None:
        """
        Download voice model and config from HuggingFace.

        Raises:
            RuntimeError: If download fails
        """
        try:
            # Download model file
            self.logger.info(f"Downloading voice model from {self.VOICE_MODEL_URL}")
            model_response = requests.get(self.VOICE_MODEL_URL, timeout=120, stream=True)
            model_response.raise_for_status()

            # Save model file with progress
            total_size = int(model_response.headers.get("content-length", 0))
            downloaded = 0
            with open(self.model_file, "wb") as f:
                for chunk in model_response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total_size > 0:
                        percent = (downloaded / total_size) * 100
                        if downloaded % (1024 * 1024) < 8192:  # Log every MB
                            self.logger.info(f"Download progress: {percent:.1f}%")

            self.logger.info(f"Voice model saved to {self.model_file}")

            # Download config file
            self.logger.info(f"Downloading config from {self.VOICE_CONFIG_URL}")
            config_response = requests.get(self.VOICE_CONFIG_URL, timeout=30)
            config_response.raise_for_status()

            with open(self.config_file, "wb") as f:
                f.write(config_response.content)

            self.logger.info(f"Voice config saved to {self.config_file}")
            self.logger.info("Voice model download complete!")

        except requests.RequestException as e:
            self.logger.error(f"Failed to download voice model: {e}")
            # Clean up partial downloads
            if self.model_file.exists():
                self.model_file.unlink()
            if self.config_file.exists():
                self.config_file.unlink()
            raise RuntimeError(f"Voice model download failed: {e}") from e

    def synthesize_to_file(self, text: str, output_path: Path) -> None:
        """
        Synthesize text to a WAV file.

        Args:
            text: Text to synthesize
            output_path: Path to save WAV file

        Raises:
            RuntimeError: If synthesis fails
        """
        if not text.strip():
            raise ValueError("Text cannot be empty")

        if not self._is_model_downloaded():
            raise RuntimeError("Voice model not downloaded")

        try:
            self.logger.info(f"Synthesizing text: '{text[:50]}...'")

            # Run piper TTS
            # Command: echo "text" | uv run piper --model <model> --output_file <output>
            result = subprocess.run(
                [
                    "uv",
                    "run",
                    "piper",
                    "--model",
                    str(self.model_file),
                    "--output_file",
                    str(output_path),
                ],
                input=text,
                text=True,
                capture_output=True,
                timeout=30,
            )

            if result.returncode != 0:
                error_msg = result.stderr or result.stdout or "Unknown error"
                self.logger.error(f"Piper synthesis failed: {error_msg}")
                raise RuntimeError(f"Piper synthesis failed: {error_msg}")

            if not output_path.exists():
                raise RuntimeError("Output file was not created")

            self.logger.info(f"Synthesis complete: {output_path}")

        except subprocess.TimeoutExpired as e:
            self.logger.error("Piper synthesis timed out")
            raise RuntimeError("Piper synthesis timed out") from e
        except Exception as e:
            self.logger.error(f"Synthesis error: {e}", exc_info=True)
            raise RuntimeError(f"Synthesis failed: {e}") from e

    def synthesize_to_wav(
        self, text: str, apply_effects: bool = True
    ) -> bytes:
        """
        Synthesize text and return WAV audio data.

        Args:
            text: Text to synthesize
            apply_effects: Whether to apply audio effects (default: True)

        Returns:
            WAV audio data as bytes

        Raises:
            RuntimeError: If synthesis fails
        """
        import tempfile

        # Create temporary file
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_file:
            tmp_path = Path(tmp_file.name)

        try:
            # Synthesize to temporary file
            self.synthesize_to_file(text, tmp_path)

            # Read audio data
            with open(tmp_path, "rb") as f:
                audio_data = f.read()

            # Apply audio effects if enabled
            if apply_effects and self.effect_settings is not None:
                try:
                    self.logger.info(
                        f"Applying audio effects: pitch={self.effect_settings.pitch_shift}, "
                        f"speed={self.effect_settings.speed_factor}, "
                        f"reverb={self.effect_settings.reverb_amount}"
                    )
                    audio_data = self.effects_processor.apply_effects(
                        audio_data, self.effect_settings
                    )
                except Exception as e:
                    self.logger.error(
                        f"Failed to apply audio effects: {e}", exc_info=True
                    )
                    # Return original audio if effects fail
                    self.logger.warning("Returning original audio without effects")

            return audio_data

        finally:
            # Clean up temporary file
            if tmp_path.exists():
                tmp_path.unlink()

    def set_effect_settings(
        self, settings: Optional[AudioEffectSettings]
    ) -> None:
        """
        Update audio effect settings.

        Args:
            settings: New effect settings (None to disable effects)
        """
        self.effect_settings = settings
        if settings:
            self.logger.info(f"Updated audio effect settings: {settings}")
        else:
            self.logger.info("Audio effects disabled")

    def get_effect_settings(self) -> Optional[AudioEffectSettings]:
        """
        Get current audio effect settings.

        Returns:
            Current effect settings or None if disabled
        """
        return self.effect_settings

    def get_voice_info(self) -> dict[str, str]:
        """
        Get information about the loaded voice model.

        Returns:
            Dictionary with voice model information
        """
        return {
            "model": "en_US-lessac-medium",
            "language": "en-US",
            "quality": "medium",
            "speaker": "Lessac",
            "model_file": str(self.model_file),
            "config_file": str(self.config_file),
            "downloaded": str(self._is_model_downloaded()),
        }
