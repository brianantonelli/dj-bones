"""Tests for audio effects processing."""

import io
import wave
from pathlib import Path

import numpy as np
import pytest

from dj_bones.tts.audio_effects import (
    AudioEffectSettings,
    AudioEffectsProcessor,
    EffectPreset,
)


def create_test_wav(duration_seconds: float = 1.0, sample_rate: int = 22050) -> bytes:
    """
    Create a test WAV file with a simple sine wave.

    Args:
        duration_seconds: Duration of the audio
        sample_rate: Sample rate in Hz

    Returns:
        WAV file data as bytes
    """
    # Generate a 440 Hz sine wave (A note)
    t = np.linspace(0, duration_seconds, int(sample_rate * duration_seconds))
    frequency = 440.0
    audio = np.sin(2 * np.pi * frequency * t)

    # Add some amplitude variation (envelope)
    envelope = np.exp(-t / (duration_seconds / 2))
    audio = audio * envelope

    # Convert to 16-bit PCM
    audio = (audio * 32767).astype(np.int16)

    # Write to WAV buffer
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, "wb") as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(audio.tobytes())

    return wav_buffer.getvalue()


class TestAudioEffectSettings:
    """Test AudioEffectSettings class."""

    def test_default_settings(self) -> None:
        """Test default settings initialization."""
        settings = AudioEffectSettings()
        assert settings.pitch_shift == 0.0
        assert settings.speed_factor == 1.0
        assert settings.reverb_amount == 0.0
        assert settings.distortion == 0.0

    def test_custom_settings(self) -> None:
        """Test custom settings initialization."""
        settings = AudioEffectSettings(
            pitch_shift=-5.0,
            speed_factor=0.8,
            reverb_amount=0.3,
            distortion=0.2,
        )
        assert settings.pitch_shift == -5.0
        assert settings.speed_factor == 0.8
        assert settings.reverb_amount == 0.3
        assert settings.distortion == 0.2

    def test_preset_normal(self) -> None:
        """Test normal preset (no effects)."""
        settings = AudioEffectSettings.from_preset(EffectPreset.NORMAL)
        assert settings.pitch_shift == 0.0
        assert settings.speed_factor == 1.0
        assert settings.reverb_amount == 0.0
        assert settings.distortion == 0.0

    def test_preset_deep_voice(self) -> None:
        """Test deep voice preset."""
        settings = AudioEffectSettings.from_preset(EffectPreset.DEEP_VOICE)
        assert settings.pitch_shift == -7.0
        assert settings.speed_factor == 0.9
        assert settings.reverb_amount == 0.0
        assert settings.distortion == 0.0

    def test_preset_ghost(self) -> None:
        """Test ghost preset with reverb."""
        settings = AudioEffectSettings.from_preset(EffectPreset.GHOST)
        assert settings.pitch_shift == -3.0
        assert settings.speed_factor == 0.85
        assert settings.reverb_amount == 0.5
        assert settings.distortion == 0.0

    def test_preset_robot(self) -> None:
        """Test robot preset with distortion."""
        settings = AudioEffectSettings.from_preset(EffectPreset.ROBOT)
        assert settings.pitch_shift == -5.0
        assert settings.speed_factor == 1.0
        assert settings.reverb_amount == 0.1
        assert settings.distortion == 0.3

    def test_preset_demon(self) -> None:
        """Test demon preset (creepiest)."""
        settings = AudioEffectSettings.from_preset(EffectPreset.DEMON)
        assert settings.pitch_shift == -10.0
        assert settings.speed_factor == 0.8
        assert settings.reverb_amount == 0.4
        assert settings.distortion == 0.0

    def test_validation_success(self) -> None:
        """Test validation passes for valid settings."""
        settings = AudioEffectSettings(
            pitch_shift=-5.0,
            speed_factor=0.8,
            reverb_amount=0.3,
            distortion=0.2,
        )
        errors = settings.validate()
        assert len(errors) == 0

    def test_validation_pitch_too_low(self) -> None:
        """Test validation fails for pitch too low."""
        settings = AudioEffectSettings(pitch_shift=-15.0)
        errors = settings.validate()
        assert len(errors) == 1
        assert "pitch_shift" in errors[0]

    def test_validation_pitch_too_high(self) -> None:
        """Test validation fails for pitch too high."""
        settings = AudioEffectSettings(pitch_shift=15.0)
        errors = settings.validate()
        assert len(errors) == 1
        assert "pitch_shift" in errors[0]

    def test_validation_speed_too_low(self) -> None:
        """Test validation fails for speed too low."""
        settings = AudioEffectSettings(speed_factor=0.3)
        errors = settings.validate()
        assert len(errors) == 1
        assert "speed_factor" in errors[0]

    def test_validation_speed_too_high(self) -> None:
        """Test validation fails for speed too high."""
        settings = AudioEffectSettings(speed_factor=2.0)
        errors = settings.validate()
        assert len(errors) == 1
        assert "speed_factor" in errors[0]

    def test_validation_reverb_negative(self) -> None:
        """Test validation fails for negative reverb."""
        settings = AudioEffectSettings(reverb_amount=-0.1)
        errors = settings.validate()
        assert len(errors) == 1
        assert "reverb_amount" in errors[0]

    def test_validation_distortion_too_high(self) -> None:
        """Test validation fails for distortion too high."""
        settings = AudioEffectSettings(distortion=1.5)
        errors = settings.validate()
        assert len(errors) == 1
        assert "distortion" in errors[0]


class TestAudioEffectsProcessor:
    """Test AudioEffectsProcessor class."""

    def test_processor_initialization(self) -> None:
        """Test processor initializes correctly."""
        processor = AudioEffectsProcessor()
        assert processor is not None

    def test_no_effects_returns_original(self) -> None:
        """Test that no effects returns original audio."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.5)
        settings = AudioEffectSettings()  # All zeros = no effects

        result = processor.apply_effects(test_wav, settings)

        # Should return identical data
        assert result == test_wav

    def test_pitch_shift_changes_audio(self) -> None:
        """Test pitch shifting modifies audio."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.5)
        settings = AudioEffectSettings(pitch_shift=-5.0)

        result = processor.apply_effects(test_wav, settings)

        # Should return different data
        assert result != test_wav
        # Should still be valid WAV
        assert result.startswith(b"RIFF")

    def test_speed_change_modifies_duration(self) -> None:
        """Test speed change affects audio duration."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=1.0, sample_rate=22050)
        settings = AudioEffectSettings(speed_factor=0.5)  # 2x slower

        result = processor.apply_effects(test_wav, settings)

        # Parse WAV to check duration
        with wave.open(io.BytesIO(result), "rb") as wav:
            sample_rate = wav.getframerate()
            n_frames = wav.getnframes()
            duration = n_frames / sample_rate

        # Should be roughly 2x longer (with some tolerance for processing)
        assert duration > 1.8  # At least 80% of 2x

    def test_reverb_adds_tail(self) -> None:
        """Test reverb effect adds echo/tail to audio."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.5)
        settings = AudioEffectSettings(reverb_amount=0.5)

        result = processor.apply_effects(test_wav, settings)

        assert result != test_wav
        assert result.startswith(b"RIFF")

    def test_distortion_modifies_audio(self) -> None:
        """Test distortion effect modifies audio."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.5)
        settings = AudioEffectSettings(distortion=0.3)

        result = processor.apply_effects(test_wav, settings)

        assert result != test_wav
        assert result.startswith(b"RIFF")

    def test_combined_effects(self) -> None:
        """Test multiple effects applied together."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.5)
        settings = AudioEffectSettings(
            pitch_shift=-7.0,
            speed_factor=0.8,
            reverb_amount=0.3,
            distortion=0.0,
        )

        result = processor.apply_effects(test_wav, settings)

        assert result != test_wav
        assert result.startswith(b"RIFF")

    def test_demon_preset_processing(self) -> None:
        """Test demon preset processing (full creepy mode)."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.5)
        settings = AudioEffectSettings.from_preset(EffectPreset.DEMON)

        result = processor.apply_effects(test_wav, settings)

        assert result != test_wav
        assert result.startswith(b"RIFF")

    def test_invalid_settings_raises_error(self) -> None:
        """Test invalid settings raise ValueError."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.5)
        settings = AudioEffectSettings(pitch_shift=20.0)  # Out of range

        with pytest.raises(ValueError, match="Invalid effect settings"):
            processor.apply_effects(test_wav, settings)

    def test_invalid_wav_raises_error(self) -> None:
        """Test invalid WAV data raises error."""
        processor = AudioEffectsProcessor()
        settings = AudioEffectSettings(pitch_shift=-5.0)

        with pytest.raises(ValueError):
            processor.apply_effects(b"not a wav file", settings)

    def test_get_preset_names(self) -> None:
        """Test getting list of preset names."""
        processor = AudioEffectsProcessor()
        names = processor.get_preset_names()

        assert "normal" in names
        assert "deep_voice" in names
        assert "ghost" in names
        assert "robot" in names
        assert "demon" in names

    def test_get_preset_settings(self) -> None:
        """Test getting settings for preset by name."""
        processor = AudioEffectsProcessor()
        settings = processor.get_preset_settings("demon")

        assert settings is not None
        assert settings.pitch_shift == -10.0
        assert settings.speed_factor == 0.8

    def test_get_invalid_preset_returns_none(self) -> None:
        """Test getting invalid preset returns None."""
        processor = AudioEffectsProcessor()
        settings = processor.get_preset_settings("invalid_preset")

        assert settings is None

    @pytest.mark.parametrize(
        "pitch_shift",
        [-12.0, -7.0, -3.0, 0.0, 3.0, 7.0, 12.0],
    )
    def test_pitch_shift_range(self, pitch_shift: float) -> None:
        """Test pitch shifting across valid range."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.3)
        settings = AudioEffectSettings(pitch_shift=pitch_shift)

        result = processor.apply_effects(test_wav, settings)

        assert result.startswith(b"RIFF")
        # Parse and verify it's valid audio
        with wave.open(io.BytesIO(result), "rb") as wav:
            assert wav.getnchannels() == 1
            assert wav.getsampwidth() == 2
            assert wav.getnframes() > 0

    @pytest.mark.parametrize(
        "speed_factor",
        [0.5, 0.7, 0.9, 1.0, 1.2, 1.5],
    )
    def test_speed_factor_range(self, speed_factor: float) -> None:
        """Test speed adjustment across valid range."""
        processor = AudioEffectsProcessor()
        test_wav = create_test_wav(duration_seconds=0.3)
        settings = AudioEffectSettings(speed_factor=speed_factor)

        result = processor.apply_effects(test_wav, settings)

        assert result.startswith(b"RIFF")
        with wave.open(io.BytesIO(result), "rb") as wav:
            assert wav.getnchannels() == 1
            assert wav.getsampwidth() == 2
            assert wav.getnframes() > 0
