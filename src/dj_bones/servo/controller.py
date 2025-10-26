"""Servo controller for managing PCA9685-based servo movements."""

import logging
import time
from typing import Optional

try:
    from adafruit_servokit import ServoKit
    SERVOKIT_IMPORT_ERROR: Optional[str] = None
except ImportError as e:
    # Allow import to succeed for development on non-Raspberry Pi systems
    ServoKit = None  # type: ignore[misc, assignment]
    SERVOKIT_IMPORT_ERROR = str(e)

from dj_bones.config.settings import Settings


class ServoController:
    """
    Controller for managing servo movements using PCA9685.

    This class provides a high-level interface to control multiple servos
    connected to a PCA9685 PWM driver board.
    """

    def __init__(self, settings: Settings) -> None:
        """
        Initialize the servo controller.

        Args:
            settings: Application settings containing servo configuration

        Raises:
            ImportError: If ServoKit is not available (not on Raspberry Pi)
            RuntimeError: If servo initialization fails
        """
        self.logger = logging.getLogger(__name__)
        self.settings = settings
        self.kit: Optional[ServoKit] = None

        if ServoKit is None:
            if SERVOKIT_IMPORT_ERROR:
                self.logger.warning(
                    f"ServoKit not available - running in mock mode. "
                    f"Import error: {SERVOKIT_IMPORT_ERROR}"
                )
            else:
                self.logger.warning(
                    "ServoKit not available - running in mock mode "
                    "(this is normal on non-Raspberry Pi systems)"
                )
            return

        try:
            self.kit = ServoKit(
                channels=settings.servo.num_channels,
                address=settings.servo.i2c_address,
                frequency=settings.servo.frequency,
            )
            self.logger.info(
                f"ServoKit initialized: {settings.servo.num_channels} channels "
                f"at address {hex(settings.servo.i2c_address)}"
            )
        except Exception as e:
            self.logger.error(f"Failed to initialize ServoKit: {e}")
            raise RuntimeError("Servo controller initialization failed") from e

    def set_angle(self, channel: int, angle: float) -> None:
        """
        Set a servo to a specific angle.

        Args:
            channel: Servo channel number (0-15 for PCA9685)
            angle: Target angle in degrees (typically 0-180)

        Raises:
            ValueError: If channel is out of range
        """
        if not 0 <= channel < self.settings.servo.num_channels:
            raise ValueError(
                f"Channel {channel} out of range (0-{self.settings.servo.num_channels - 1})"
            )

        if self.kit is None:
            self.logger.debug(f"Mock mode: Setting channel {channel} to {angle} degrees")
            return

        try:
            self.kit.servo[channel].angle = angle
            self.logger.debug(f"Channel {channel} set to {angle} degrees")
        except Exception as e:
            self.logger.error(f"Failed to set servo {channel} to {angle} degrees: {e}")
            raise

    def set_multiple_angles(self, angles: dict[int, float]) -> None:
        """
        Set multiple servos to specified angles simultaneously.

        Args:
            angles: Dictionary mapping channel numbers to target angles
        """
        for channel, angle in angles.items():
            self.set_angle(channel, angle)

    def sweep(self, channel: int, start: float, end: float, duration: float = 1.0) -> None:
        """
        Smoothly sweep a servo from start to end angle over a duration.

        Args:
            channel: Servo channel number
            start: Starting angle in degrees
            end: Ending angle in degrees
            duration: Time to complete the sweep in seconds
        """
        steps = 50  # Number of intermediate positions
        delay = duration / steps
        step_size = (end - start) / steps

        for i in range(steps + 1):
            angle = start + (step_size * i)
            self.set_angle(channel, angle)
            time.sleep(delay)

    def center_all(self) -> None:
        """Set all servos to their center position (90 degrees)."""
        self.logger.info("Centering all servos")
        for channel in range(self.settings.servo.num_channels):
            self.set_angle(channel, 90.0)

    def reset(self) -> None:
        """Reset all servos to neutral/center position."""
        self.center_all()

    def disable_all(self) -> None:
        """Disable PWM output on all channels to prevent servo jitter."""
        if self.kit is None:
            self.logger.debug("Mock mode: Disabling all servos")
            return

        self.logger.info("Disabling all servos")
        for channel in range(self.settings.servo.num_channels):
            try:
                self.kit.servo[channel].angle = None  # type: ignore[assignment]
            except Exception as e:
                self.logger.warning(f"Failed to disable servo {channel}: {e}")
