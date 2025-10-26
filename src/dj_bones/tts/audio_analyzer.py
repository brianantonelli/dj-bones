"""Audio analyzer for real-time amplitude calculation and jaw sync."""

import logging
import wave
from pathlib import Path
from typing import Iterator, Optional

import numpy as np


class AudioAnalyzer:
    """
    Real-time audio analyzer for calculating RMS amplitude.

    Used to synchronize jaw servo movements with synthesized speech
    by analyzing audio amplitude in real-time.
    """

    def __init__(
        self,
        chunk_size_ms: int = 20,
        smoothing_factor: float = 0.3,
        threshold: float = 0.02,
    ) -> None:
        """
        Initialize the audio analyzer.

        Args:
            chunk_size_ms: Size of audio chunks to analyze in milliseconds
            smoothing_factor: Exponential smoothing factor (0.0-1.0)
            threshold: Amplitude threshold for jaw opening (0.0-1.0)
        """
        self.logger = logging.getLogger(__name__)
        self.chunk_size_ms = chunk_size_ms
        self.smoothing_factor = max(0.0, min(1.0, smoothing_factor))
        self.threshold = max(0.0, min(1.0, threshold))

        # State
        self.smoothed_amplitude: float = 0.0
        self.peak_amplitude: float = 0.0

        self.logger.info(
            f"AudioAnalyzer initialized: chunk={chunk_size_ms}ms, "
            f"smoothing={smoothing_factor:.2f}, threshold={threshold:.3f}"
        )

    def analyze_wav_file(self, wav_path: Path) -> Iterator[float]:
        """
        Analyze a WAV file and yield normalized amplitude values.

        Reads the WAV file in chunks and calculates RMS amplitude for each chunk,
        yielding normalized values (0.0-1.0) suitable for jaw servo control.

        Args:
            wav_path: Path to WAV file

        Yields:
            Normalized amplitude values (0.0-1.0)

        Raises:
            FileNotFoundError: If WAV file doesn't exist
            RuntimeError: If WAV file cannot be read
        """
        if not wav_path.exists():
            raise FileNotFoundError(f"WAV file not found: {wav_path}")

        try:
            with wave.open(str(wav_path), "rb") as wav_file:
                # Get audio parameters
                channels = wav_file.getnchannels()
                sample_width = wav_file.getsampwidth()
                framerate = wav_file.getframerate()
                n_frames = wav_file.getnframes()

                self.logger.info(
                    f"Analyzing WAV: {channels}ch, {sample_width}B, "
                    f"{framerate}Hz, {n_frames} frames"
                )

                # Calculate chunk size in frames
                chunk_frames = int((self.chunk_size_ms / 1000.0) * framerate)

                # Reset state
                self.smoothed_amplitude = 0.0
                self.peak_amplitude = 0.0

                # Read and analyze chunks
                while True:
                    frames = wav_file.readframes(chunk_frames)
                    if not frames:
                        break

                    # Calculate amplitude for this chunk
                    amplitude = self._calculate_chunk_amplitude(
                        frames, channels, sample_width
                    )

                    # Update peak for normalization
                    if amplitude > self.peak_amplitude:
                        self.peak_amplitude = amplitude

                    # Normalize and smooth
                    normalized = self._normalize_amplitude(amplitude)
                    smoothed = self._smooth_amplitude(normalized)

                    yield smoothed

        except wave.Error as e:
            self.logger.error(f"WAV file error: {e}")
            raise RuntimeError(f"Failed to read WAV file: {e}") from e
        except Exception as e:
            self.logger.error(f"Unexpected error analyzing WAV: {e}", exc_info=True)
            raise RuntimeError(f"WAV analysis failed: {e}") from e

    def _calculate_chunk_amplitude(
        self, frames: bytes, channels: int, sample_width: int
    ) -> float:
        """
        Calculate RMS amplitude for an audio chunk.

        Args:
            frames: Raw audio frame data
            channels: Number of audio channels
            sample_width: Bytes per sample

        Returns:
            RMS amplitude value
        """
        # Convert bytes to numpy array
        if sample_width == 1:
            # 8-bit unsigned
            dtype = np.uint8
            audio_data = np.frombuffer(frames, dtype=dtype).astype(np.float32)
            audio_data = (audio_data - 128.0) / 128.0
        elif sample_width == 2:
            # 16-bit signed
            dtype = np.int16
            audio_data = np.frombuffer(frames, dtype=dtype).astype(np.float32)
            audio_data = audio_data / 32768.0
        elif sample_width == 4:
            # 32-bit signed
            dtype = np.int32
            audio_data = np.frombuffer(frames, dtype=dtype).astype(np.float32)
            audio_data = audio_data / 2147483648.0
        else:
            # Unsupported format, return 0
            self.logger.warning(f"Unsupported sample width: {sample_width}")
            return 0.0

        # Handle multi-channel by averaging
        if channels > 1:
            audio_data = audio_data.reshape(-1, channels)
            audio_data = np.mean(audio_data, axis=1)

        # Calculate RMS (Root Mean Square)
        if len(audio_data) == 0:
            return 0.0

        rms = np.sqrt(np.mean(audio_data**2))
        return float(rms)

    def _normalize_amplitude(self, amplitude: float) -> float:
        """
        Normalize amplitude to 0.0-1.0 range.

        Args:
            amplitude: Raw amplitude value

        Returns:
            Normalized amplitude (0.0-1.0)
        """
        if self.peak_amplitude <= 0.0:
            return 0.0

        # Normalize using peak amplitude with some headroom
        normalized = amplitude / (self.peak_amplitude * 1.2)
        return max(0.0, min(1.0, normalized))

    def _smooth_amplitude(self, amplitude: float) -> float:
        """
        Apply exponential smoothing to amplitude.

        Args:
            amplitude: Current amplitude value

        Returns:
            Smoothed amplitude value
        """
        # Exponential moving average
        self.smoothed_amplitude = (
            self.smoothing_factor * amplitude
            + (1.0 - self.smoothing_factor) * self.smoothed_amplitude
        )
        return self.smoothed_amplitude

    def calculate_jaw_angle(
        self,
        amplitude: float,
        closed_angle: float,
        open_angle: float,
        sensitivity: float = 1.0,
    ) -> float:
        """
        Calculate jaw servo angle based on audio amplitude.

        Args:
            amplitude: Normalized amplitude (0.0-1.0)
            closed_angle: Jaw closed position in degrees
            open_angle: Jaw open position in degrees
            sensitivity: Sensitivity multiplier (0.5-2.0)

        Returns:
            Target jaw angle in degrees
        """
        # Apply threshold
        if amplitude < self.threshold:
            return closed_angle

        # Calculate normalized opening (0.0-1.0)
        # Subtract threshold and rescale to 0-1
        adjusted_amplitude = (amplitude - self.threshold) / (1.0 - self.threshold)
        adjusted_amplitude = max(0.0, min(1.0, adjusted_amplitude))

        # Apply sensitivity
        adjusted_amplitude *= sensitivity

        # Calculate angle
        angle_range = open_angle - closed_angle
        target_angle = closed_angle + (angle_range * adjusted_amplitude)

        return target_angle

    def reset(self) -> None:
        """Reset analyzer state."""
        self.smoothed_amplitude = 0.0
        self.peak_amplitude = 0.0
        self.logger.debug("AudioAnalyzer reset")

    def get_stats(self) -> dict[str, float]:
        """
        Get current analyzer statistics.

        Returns:
            Dictionary with current stats
        """
        return {
            "smoothed_amplitude": self.smoothed_amplitude,
            "peak_amplitude": self.peak_amplitude,
            "threshold": self.threshold,
            "smoothing_factor": self.smoothing_factor,
        }
