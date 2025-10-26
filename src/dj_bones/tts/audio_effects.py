"""Audio effects for creepy TTS voice modifications."""

import io
import logging
import wave
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import numpy as np
from scipy import signal
from scipy.interpolate import interp1d


class EffectPreset(Enum):
    """Predefined audio effect presets for different spooky voices."""

    NORMAL = "normal"
    DEEP_VOICE = "deep_voice"
    GHOST = "ghost"
    ROBOT = "robot"
    DEMON = "demon"


@dataclass
class AudioEffectSettings:
    """Configuration for audio effects."""

    pitch_shift: float = 0.0  # Semitones (-12 to 12, negative = deeper)
    speed_factor: float = 1.0  # Playback speed (0.5 to 1.5, lower = slower)
    reverb_amount: float = 0.0  # Reverb intensity (0 to 1)
    distortion: float = 0.0  # Distortion amount (0 to 1, bit crushing effect)

    @classmethod
    def from_preset(cls, preset: EffectPreset) -> "AudioEffectSettings":
        """
        Create settings from a preset.

        Args:
            preset: Effect preset to use

        Returns:
            AudioEffectSettings with preset values
        """
        presets = {
            EffectPreset.NORMAL: cls(
                pitch_shift=0.0, speed_factor=1.0, reverb_amount=0.0, distortion=0.0
            ),
            EffectPreset.DEEP_VOICE: cls(
                pitch_shift=-7.0, speed_factor=0.9, reverb_amount=0.0, distortion=0.0
            ),
            EffectPreset.GHOST: cls(
                pitch_shift=-3.0, speed_factor=0.85, reverb_amount=0.5, distortion=0.0
            ),
            EffectPreset.ROBOT: cls(
                pitch_shift=-5.0, speed_factor=1.0, reverb_amount=0.1, distortion=0.3
            ),
            EffectPreset.DEMON: cls(
                pitch_shift=-10.0, speed_factor=0.8, reverb_amount=0.4, distortion=0.0
            ),
        }
        return presets[preset]

    def validate(self) -> list[str]:
        """
        Validate settings are within acceptable ranges.

        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []

        if not -12.0 <= self.pitch_shift <= 12.0:
            errors.append(f"pitch_shift must be -12 to 12, got {self.pitch_shift}")

        if not 0.5 <= self.speed_factor <= 1.5:
            errors.append(f"speed_factor must be 0.5 to 1.5, got {self.speed_factor}")

        if not 0.0 <= self.reverb_amount <= 1.0:
            errors.append(f"reverb_amount must be 0 to 1, got {self.reverb_amount}")

        if not 0.0 <= self.distortion <= 1.0:
            errors.append(f"distortion must be 0 to 1, got {self.distortion}")

        return errors


class AudioEffectsProcessor:
    """
    Processor for applying spooky audio effects to WAV files.

    Uses numpy and scipy for efficient audio processing without
    requiring external tools like ffmpeg.
    """

    def __init__(self) -> None:
        """Initialize the audio effects processor."""
        self.logger = logging.getLogger(__name__)

    def apply_effects(
        self, wav_data: bytes, settings: AudioEffectSettings
    ) -> bytes:
        """
        Apply audio effects to WAV data.

        Args:
            wav_data: Input WAV file data as bytes
            settings: Effect settings to apply

        Returns:
            Modified WAV file data as bytes

        Raises:
            ValueError: If settings are invalid or WAV data is corrupted
        """
        # Validate settings
        errors = settings.validate()
        if errors:
            raise ValueError(f"Invalid effect settings: {', '.join(errors)}")

        # Check if any effects are enabled
        if (
            settings.pitch_shift == 0.0
            and settings.speed_factor == 1.0
            and settings.reverb_amount == 0.0
            and settings.distortion == 0.0
        ):
            # No effects to apply, return original
            return wav_data

        try:
            # Load WAV data
            audio_array, sample_rate = self._load_wav(wav_data)

            # Apply effects in sequence
            if settings.speed_factor != 1.0:
                audio_array = self._apply_speed_change(
                    audio_array, settings.speed_factor
                )

            if settings.pitch_shift != 0.0:
                audio_array = self._apply_pitch_shift(
                    audio_array, sample_rate, settings.pitch_shift
                )

            if settings.reverb_amount > 0.0:
                audio_array = self._apply_reverb(audio_array, sample_rate, settings.reverb_amount)

            if settings.distortion > 0.0:
                audio_array = self._apply_distortion(audio_array, settings.distortion)

            # Convert back to WAV
            return self._save_wav(audio_array, sample_rate)

        except Exception as e:
            self.logger.error(f"Error applying audio effects: {e}", exc_info=True)
            raise ValueError(f"Failed to apply audio effects: {e}") from e

    def _load_wav(self, wav_data: bytes) -> tuple[np.ndarray, int]:
        """
        Load WAV data into numpy array.

        Args:
            wav_data: WAV file data as bytes

        Returns:
            Tuple of (audio array normalized to [-1, 1], sample rate)
        """
        with wave.open(io.BytesIO(wav_data), "rb") as wav_file:
            sample_rate = wav_file.getframerate()
            n_channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            n_frames = wav_file.getnframes()

            # Read raw audio data
            raw_data = wav_file.readframes(n_frames)

            # Convert to numpy array based on sample width
            if sample_width == 1:  # 8-bit
                audio_array = np.frombuffer(raw_data, dtype=np.uint8)
                audio_array = (audio_array.astype(np.float32) - 128) / 128.0
            elif sample_width == 2:  # 16-bit
                audio_array = np.frombuffer(raw_data, dtype=np.int16)
                audio_array = audio_array.astype(np.float32) / 32768.0
            elif sample_width == 4:  # 32-bit
                audio_array = np.frombuffer(raw_data, dtype=np.int32)
                audio_array = audio_array.astype(np.float32) / 2147483648.0
            else:
                raise ValueError(f"Unsupported sample width: {sample_width}")

            # Handle multi-channel audio (convert to mono for processing)
            if n_channels > 1:
                audio_array = audio_array.reshape(-1, n_channels)
                audio_array = np.mean(audio_array, axis=1)

            return audio_array, sample_rate

    def _save_wav(self, audio_array: np.ndarray, sample_rate: int) -> bytes:
        """
        Save numpy array to WAV bytes.

        Args:
            audio_array: Audio data as numpy array (normalized to [-1, 1])
            sample_rate: Sample rate in Hz

        Returns:
            WAV file data as bytes
        """
        # Clip values to [-1, 1]
        audio_array = np.clip(audio_array, -1.0, 1.0)

        # Convert to 16-bit PCM
        audio_int16 = (audio_array * 32767).astype(np.int16)

        # Write to WAV
        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            wav_file.setnchannels(1)  # Mono
            wav_file.setsampwidth(2)  # 16-bit
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(audio_int16.tobytes())

        return wav_buffer.getvalue()

    def _apply_speed_change(
        self, audio_array: np.ndarray, speed_factor: float
    ) -> np.ndarray:
        """
        Change playback speed using resampling.

        Args:
            audio_array: Input audio data
            speed_factor: Speed multiplier (< 1.0 = slower, > 1.0 = faster)

        Returns:
            Speed-adjusted audio data
        """
        if speed_factor == 1.0:
            return audio_array

        # Calculate new length
        new_length = int(len(audio_array) / speed_factor)

        # Resample using linear interpolation
        old_indices = np.arange(len(audio_array))
        new_indices = np.linspace(0, len(audio_array) - 1, new_length)

        interpolator = interp1d(old_indices, audio_array, kind="linear")
        resampled = interpolator(new_indices)

        return resampled

    def _apply_pitch_shift(
        self, audio_array: np.ndarray, sample_rate: int, semitones: float
    ) -> np.ndarray:
        """
        Shift pitch using phase vocoder technique.

        This implementation uses a simplified approach: change speed
        then resample back to original duration. For more advanced
        pitch shifting, a full phase vocoder would be needed.

        Args:
            audio_array: Input audio data
            sample_rate: Sample rate in Hz
            semitones: Pitch shift in semitones (negative = lower)

        Returns:
            Pitch-shifted audio data
        """
        if semitones == 0.0:
            return audio_array

        # Calculate pitch ratio (2^(semitones/12))
        pitch_ratio = 2.0 ** (semitones / 12.0)

        # Method: Resample to change pitch, then time-stretch back to original length
        # Step 1: Resample to change pitch (this also changes speed)
        new_length = int(len(audio_array) * pitch_ratio)
        old_indices = np.arange(len(audio_array))
        new_indices = np.linspace(0, len(audio_array) - 1, new_length)

        interpolator = interp1d(old_indices, audio_array, kind="cubic", fill_value="extrapolate")
        pitch_shifted = interpolator(new_indices)

        # Step 2: Time-stretch back to original length (keeping new pitch)
        original_length = len(audio_array)
        final_indices = np.linspace(0, len(pitch_shifted) - 1, original_length)
        final_interpolator = interp1d(
            np.arange(len(pitch_shifted)), pitch_shifted, kind="cubic", fill_value="extrapolate"
        )
        result = final_interpolator(final_indices)

        return result

    def _apply_reverb(
        self, audio_array: np.ndarray, sample_rate: int, amount: float
    ) -> np.ndarray:
        """
        Apply reverb effect using multiple delays.

        Args:
            audio_array: Input audio data
            sample_rate: Sample rate in Hz
            amount: Reverb intensity (0 to 1)

        Returns:
            Audio with reverb effect
        """
        if amount == 0.0:
            return audio_array

        # Create impulse response for reverb
        # Using multiple exponentially decaying delays for a simple reverb
        reverb_length = int(0.3 * sample_rate)  # 300ms reverb tail

        # Multiple delay taps with exponential decay
        delays_ms = [50, 70, 100, 150, 200, 250]  # Delay times in ms
        gains = [0.3, 0.25, 0.2, 0.15, 0.1, 0.08]  # Relative gains

        # Create impulse response
        impulse_response = np.zeros(reverb_length)
        impulse_response[0] = 1.0  # Direct sound

        for delay_ms, gain in zip(delays_ms, gains):
            delay_samples = int(delay_ms * sample_rate / 1000)
            if delay_samples < reverb_length:
                impulse_response[delay_samples] += gain * amount

        # Apply exponential decay
        decay_time = 0.2  # 200ms decay constant
        decay = np.exp(-np.arange(reverb_length) / (decay_time * sample_rate))
        impulse_response *= decay

        # Convolve audio with impulse response
        reverbed = signal.fftconvolve(audio_array, impulse_response, mode="same")

        # Mix with original (wet/dry mix)
        mix_ratio = amount * 0.5  # Max 50% wet signal
        result = (1 - mix_ratio) * audio_array + mix_ratio * reverbed

        return result

    def _apply_distortion(self, audio_array: np.ndarray, amount: float) -> np.ndarray:
        """
        Apply distortion effect using bit crushing and clipping.

        Args:
            audio_array: Input audio data
            amount: Distortion intensity (0 to 1)

        Returns:
            Distorted audio data
        """
        if amount == 0.0:
            return audio_array

        # Bit depth reduction (bit crushing)
        # Reduce effective bit depth based on distortion amount
        target_bits = int(16 - (amount * 12))  # 16 bits down to 4 bits
        quantization_levels = 2 ** target_bits

        # Quantize
        quantized = np.round(audio_array * quantization_levels) / quantization_levels

        # Soft clipping for additional harmonic distortion
        clip_threshold = 1.0 - (amount * 0.5)
        clipped = np.tanh(quantized / clip_threshold) * clip_threshold

        # Mix with original
        mix_ratio = amount
        result = (1 - mix_ratio) * audio_array + mix_ratio * clipped

        return result

    def get_preset_names(self) -> list[str]:
        """
        Get list of available preset names.

        Returns:
            List of preset names
        """
        return [preset.value for preset in EffectPreset]

    def get_preset_settings(self, preset_name: str) -> Optional[AudioEffectSettings]:
        """
        Get settings for a named preset.

        Args:
            preset_name: Name of the preset

        Returns:
            AudioEffectSettings for the preset, or None if not found
        """
        try:
            preset = EffectPreset(preset_name)
            return AudioEffectSettings.from_preset(preset)
        except ValueError:
            return None
