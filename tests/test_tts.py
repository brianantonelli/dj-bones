"""Unit tests for TTS components."""

import tempfile
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

import pytest
import numpy as np

from dj_bones.config.settings import Settings, TTSConfig
from dj_bones.tts.audio_analyzer import AudioAnalyzer
from dj_bones.tts.piper_client import PiperClient
from dj_bones.tts.speech_controller import SpeechController


class TestAudioAnalyzer:
    """Tests for AudioAnalyzer class."""

    def test_initialization(self):
        """Test AudioAnalyzer initialization."""
        analyzer = AudioAnalyzer(chunk_size_ms=20, smoothing_factor=0.3, threshold=0.02)

        assert analyzer.chunk_size_ms == 20
        assert analyzer.smoothing_factor == 0.3
        assert analyzer.threshold == 0.02
        assert analyzer.smoothed_amplitude == 0.0
        assert analyzer.peak_amplitude == 0.0

    def test_smoothing_factor_bounds(self):
        """Test smoothing factor is bounded between 0 and 1."""
        analyzer1 = AudioAnalyzer(smoothing_factor=-0.5)
        assert analyzer1.smoothing_factor == 0.0

        analyzer2 = AudioAnalyzer(smoothing_factor=1.5)
        assert analyzer2.smoothing_factor == 1.0

    def test_calculate_jaw_angle_below_threshold(self):
        """Test jaw angle calculation when below threshold."""
        analyzer = AudioAnalyzer(threshold=0.1)

        angle = analyzer.calculate_jaw_angle(
            amplitude=0.05,
            closed_angle=180.0,
            open_angle=122.0,
            sensitivity=1.0
        )

        assert angle == 180.0  # Should return closed angle

    def test_calculate_jaw_angle_above_threshold(self):
        """Test jaw angle calculation when above threshold."""
        analyzer = AudioAnalyzer(threshold=0.1)

        angle = analyzer.calculate_jaw_angle(
            amplitude=0.5,
            closed_angle=180.0,
            open_angle=122.0,
            sensitivity=1.0
        )

        # Should be between closed and open
        assert 122.0 <= angle <= 180.0

    def test_reset(self):
        """Test analyzer reset."""
        analyzer = AudioAnalyzer()
        analyzer.smoothed_amplitude = 0.5
        analyzer.peak_amplitude = 0.8

        analyzer.reset()

        assert analyzer.smoothed_amplitude == 0.0
        assert analyzer.peak_amplitude == 0.0

    def test_get_stats(self):
        """Test getting analyzer statistics."""
        analyzer = AudioAnalyzer(smoothing_factor=0.3, threshold=0.02)
        stats = analyzer.get_stats()

        assert "smoothed_amplitude" in stats
        assert "peak_amplitude" in stats
        assert "threshold" in stats
        assert "smoothing_factor" in stats
        assert stats["threshold"] == 0.02
        assert stats["smoothing_factor"] == 0.3


class TestPiperClient:
    """Tests for PiperClient class."""

    @patch('dj_bones.tts.piper_client.subprocess.run')
    def test_check_piper_installation(self, mock_run):
        """Test checking for piper installation."""
        mock_run.return_value = Mock(returncode=0, stdout="Piper version 1.2.0")

        with tempfile.TemporaryDirectory() as tmpdir:
            voice_path = Path(tmpdir) / "voices"
            voice_path.mkdir()

            # Create mock model files to skip download
            model_file = voice_path / "en_US-lessac-medium.onnx"
            config_file = voice_path / "en_US-lessac-medium.onnx.json"
            model_file.touch()
            config_file.touch()

            client = PiperClient(voice_path)
            assert client.model_file.exists()
            assert client.config_file.exists()

    def test_is_model_downloaded(self):
        """Test checking if model is downloaded."""
        with tempfile.TemporaryDirectory() as tmpdir:
            voice_path = Path(tmpdir)

            # Mock piper check
            with patch('dj_bones.tts.piper_client.subprocess.run') as mock_run:
                mock_run.return_value = Mock(returncode=0, stdout="Piper version 1.2.0")

                client = PiperClient(voice_path)

                # Initially not downloaded
                assert not client._is_model_downloaded()

                # Create files
                client.model_file.touch()
                client.config_file.touch()

                # Now downloaded
                assert client._is_model_downloaded()

    def test_get_voice_info(self):
        """Test getting voice model information."""
        with tempfile.TemporaryDirectory() as tmpdir:
            voice_path = Path(tmpdir)

            with patch('dj_bones.tts.piper_client.subprocess.run') as mock_run:
                mock_run.return_value = Mock(returncode=0, stdout="Piper version 1.2.0")

                # Create mock files
                (voice_path / "en_US-lessac-medium.onnx").touch()
                (voice_path / "en_US-lessac-medium.onnx.json").touch()

                client = PiperClient(voice_path)
                info = client.get_voice_info()

                assert info["model"] == "en_US-lessac-medium"
                assert info["language"] == "en-US"
                assert info["quality"] == "medium"
                assert info["downloaded"] == "True"


class TestSpeechController:
    """Tests for SpeechController class."""

    @pytest.fixture
    def mock_components(self):
        """Create mock components for testing."""
        mock_piper = Mock(spec=PiperClient)
        mock_servo = Mock()

        settings = Settings()
        settings.tts = TTSConfig()
        settings.jaw.channel = 0
        settings.jaw.closed_angle = 180.0
        settings.jaw.open_angle = 122.0

        return mock_piper, mock_servo, settings

    @patch('dj_bones.tts.speech_controller.pygame')
    def test_initialization(self, mock_pygame, mock_components):
        """Test SpeechController initialization."""
        mock_piper, mock_servo, settings = mock_components

        controller = SpeechController(
            piper_client=mock_piper,
            servo_controller=mock_servo,
            settings=settings
        )

        assert controller.jaw_channel == 0
        assert controller.jaw_closed_angle == 180.0
        assert controller.jaw_open_angle == 122.0
        assert controller.jaw_sync_enabled is True

    @patch('dj_bones.tts.speech_controller.pygame')
    def test_is_speaking(self, mock_pygame, mock_components):
        """Test checking speaking status."""
        mock_piper, mock_servo, settings = mock_components

        controller = SpeechController(
            piper_client=mock_piper,
            servo_controller=mock_servo,
            settings=settings
        )

        assert controller.is_speaking() is False

    @patch('dj_bones.tts.speech_controller.pygame')
    def test_set_jaw_sync_enabled(self, mock_pygame, mock_components):
        """Test enabling/disabling jaw sync."""
        mock_piper, mock_servo, settings = mock_components

        controller = SpeechController(
            piper_client=mock_piper,
            servo_controller=mock_servo,
            settings=settings
        )

        controller.set_jaw_sync_enabled(False)
        assert controller.jaw_sync_enabled is False

        controller.set_jaw_sync_enabled(True)
        assert controller.jaw_sync_enabled is True

    @patch('dj_bones.tts.speech_controller.pygame')
    def test_set_jaw_sync_sensitivity(self, mock_pygame, mock_components):
        """Test setting jaw sync sensitivity."""
        mock_piper, mock_servo, settings = mock_components

        controller = SpeechController(
            piper_client=mock_piper,
            servo_controller=mock_servo,
            settings=settings
        )

        controller.set_jaw_sync_sensitivity(1.5)
        assert controller.jaw_sync_sensitivity == 1.5

        # Test bounds
        controller.set_jaw_sync_sensitivity(0.3)
        assert controller.jaw_sync_sensitivity == 0.5  # Min

        controller.set_jaw_sync_sensitivity(3.0)
        assert controller.jaw_sync_sensitivity == 2.0  # Max

    @patch('dj_bones.tts.speech_controller.pygame')
    def test_list_audio_devices(self, mock_pygame, mock_components):
        """Test listing audio devices."""
        mock_piper, mock_servo, settings = mock_components

        controller = SpeechController(
            piper_client=mock_piper,
            servo_controller=mock_servo,
            settings=settings
        )

        devices = controller.list_audio_devices()

        assert isinstance(devices, list)
        assert len(devices) > 0
        assert devices[0]["name"] == "Default Device"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
