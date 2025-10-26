"""Bluetooth speaker management using bluetoothctl."""

import logging
import re
import subprocess
from typing import Optional


class BluetoothManager:
    """
    Manage Bluetooth speaker connections using bluetoothctl.

    This class provides methods to query Bluetooth device status,
    get connected device information, and reconnect to devices.
    """

    def __init__(self, device_mac: str = "") -> None:
        """
        Initialize the Bluetooth manager.

        Args:
            device_mac: MAC address of the Bluetooth speaker to monitor
        """
        self.logger = logging.getLogger(__name__)
        self.device_mac = device_mac
        self._last_known_device: Optional[str] = device_mac if device_mac else None
        self._check_bluetoothctl_available()

    def _check_bluetoothctl_available(self) -> bool:
        """
        Check if bluetoothctl is available on the system.

        Returns:
            True if bluetoothctl is available, False otherwise
        """
        try:
            result = subprocess.run(
                ["which", "bluetoothctl"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            available = result.returncode == 0
            if not available:
                self.logger.warning("bluetoothctl is not available on this system")
            return available
        except Exception as e:
            self.logger.error(f"Error checking for bluetoothctl: {e}")
            return False

    def _run_bluetoothctl_command(self, command: str, timeout: int = 5) -> str:
        """
        Run a bluetoothctl command and return the output.

        Args:
            command: Command to run (without 'bluetoothctl' prefix)
            timeout: Command timeout in seconds

        Returns:
            Command output as string

        Raises:
            subprocess.TimeoutExpired: If command times out
            subprocess.CalledProcessError: If command fails
        """
        full_command = f"bluetoothctl {command}"
        self.logger.debug(f"Running command: {full_command}")

        try:
            result = subprocess.run(
                full_command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return result.stdout
        except subprocess.TimeoutExpired:
            self.logger.error(f"Command timed out: {full_command}")
            raise
        except Exception as e:
            self.logger.error(f"Error running bluetoothctl command: {e}")
            raise

    def _parse_device_info(self, info_output: str) -> dict:
        """
        Parse the output of 'bluetoothctl info' command.

        Args:
            info_output: Output from bluetoothctl info command

        Returns:
            Dictionary with device information
        """
        device_info = {
            "connected": False,
            "device_name": None,
            "device_mac": None,
            "battery_level": None,
            "is_audio_sink": False,
        }

        # Parse MAC address from first line (case-insensitive for hex digits)
        mac_match = re.search(r"Device ([A-Fa-f0-9:]{17})", info_output)
        if mac_match:
            device_info["device_mac"] = mac_match.group(1)

        # Parse device name
        name_match = re.search(r"Name: (.+)", info_output)
        if name_match:
            device_info["device_name"] = name_match.group(1).strip()

        # Check if connected
        connected_match = re.search(r"Connected: (yes|no)", info_output, re.IGNORECASE)
        if connected_match:
            device_info["connected"] = connected_match.group(1).lower() == "yes"

        # Check for audio sink UUID (indicates audio device)
        # AudioSink UUID: 0000110b-0000-1000-8000-00805f9b34fb
        if "0000110b-0000-1000-8000-00805f9b34fb" in info_output.lower():
            device_info["is_audio_sink"] = True

        # Try to parse battery level if available
        battery_match = re.search(r"Battery Percentage: .*\(([0-9]+)\)", info_output)
        if battery_match:
            device_info["battery_level"] = int(battery_match.group(1))

        return device_info

    def get_paired_devices(self) -> list[str]:
        """
        Get list of paired device MAC addresses.

        Returns:
            List of MAC addresses of paired devices
        """
        try:
            output = self._run_bluetoothctl_command("paired-devices")
            # Parse output: "Device AA:BB:CC:DD:EE:FF Device Name" (case-insensitive)
            mac_addresses = re.findall(r"Device ([A-Fa-f0-9:]{17})", output)
            return mac_addresses
        except Exception as e:
            self.logger.error(f"Error getting paired devices: {e}")
            return []

    def get_device_info(self, mac_address: str) -> Optional[dict]:
        """
        Get detailed information about a specific device.

        Args:
            mac_address: MAC address of the device

        Returns:
            Dictionary with device information, or None if error
        """
        try:
            output = self._run_bluetoothctl_command(f"info {mac_address}")
            return self._parse_device_info(output)
        except Exception as e:
            self.logger.error(f"Error getting device info for {mac_address}: {e}")
            return None

    def get_connected_audio_device(self) -> Optional[dict]:
        """
        Find and return information about the connected audio device.

        Returns:
            Dictionary with device information, or None if no audio device connected
        """
        try:
            # If we have a configured MAC, just check that device
            if self.device_mac:
                device_info = self.get_device_info(self.device_mac)
                if device_info and device_info["connected"]:
                    # self.logger.info(
                    #     f"Configured device connected: {device_info['device_name']} ({self.device_mac})"
                    # )
                    return device_info
                else:
                    self.logger.debug(f"Configured device {self.device_mac} not connected")
                    return None

            # Fallback: scan all paired devices
            paired_devices = self.get_paired_devices()

            if not paired_devices:
                self.logger.debug("No paired devices found")
                return None

            # Check each device to find connected audio sink
            for mac in paired_devices:
                device_info = self.get_device_info(mac)
                if device_info and device_info["connected"] and device_info["is_audio_sink"]:
                    self.logger.info(
                        f"Found connected audio device: {device_info['device_name']} ({mac})"
                    )
                    self._last_known_device = mac
                    return device_info

            self.logger.debug("No connected audio device found")
            return None

        except Exception as e:
            self.logger.error(f"Error finding connected audio device: {e}")
            return None

    def get_status(self) -> dict:
        """
        Get current Bluetooth audio device status.

        Returns:
            Dictionary with status information:
            {
                "available": bool,  # bluetoothctl available
                "connected": bool,
                "device_name": str or None,
                "device_mac": str or None,
                "battery_level": int or None,
                "is_audio_sink": bool,
                "error": str or None
            }
        """
        # Check if bluetoothctl is available
        if not self._check_bluetoothctl_available():
            return {
                "available": False,
                "connected": False,
                "device_name": None,
                "device_mac": None,
                "battery_level": None,
                "is_audio_sink": False,
                "error": "bluetoothctl not available",
            }

        try:
            # Get connected audio device
            device_info = self.get_connected_audio_device()

            if device_info:
                return {
                    "available": True,
                    "connected": device_info["connected"],
                    "device_name": device_info["device_name"],
                    "device_mac": device_info["device_mac"],
                    "battery_level": device_info["battery_level"],
                    "is_audio_sink": device_info["is_audio_sink"],
                    "error": None,
                }
            else:
                return {
                    "available": True,
                    "connected": False,
                    "device_name": None,
                    "device_mac": None,
                    "battery_level": None,
                    "is_audio_sink": False,
                    "error": None,
                }

        except Exception as e:
            error_msg = f"Error getting Bluetooth status: {e}"
            self.logger.error(error_msg)
            return {
                "available": True,
                "connected": False,
                "device_name": None,
                "device_mac": None,
                "battery_level": None,
                "is_audio_sink": False,
                "error": error_msg,
            }

    def reconnect(self, mac_address: Optional[str] = None) -> bool:
        """
        Reconnect to a Bluetooth device.

        Args:
            mac_address: MAC address to reconnect to. If None, uses last known device.

        Returns:
            True if reconnection successful, False otherwise
        """
        # Use provided MAC or fall back to last known device
        target_mac = mac_address or self._last_known_device

        if not target_mac:
            self.logger.error("No MAC address provided and no last known device")
            return False

        try:
            self.logger.info(f"Attempting to reconnect to {target_mac}")

            # Run connect command
            output = self._run_bluetoothctl_command(f"connect {target_mac}", timeout=15)

            # Check if connection was successful
            if "connection successful" in output.lower() or "connected: yes" in output.lower():
                self.logger.info(f"Successfully reconnected to {target_mac}")
                self._last_known_device = target_mac
                return True
            else:
                self.logger.warning(f"Reconnection may have failed: {output}")
                return False

        except subprocess.TimeoutExpired:
            self.logger.error(f"Reconnection to {target_mac} timed out")
            return False
        except Exception as e:
            self.logger.error(f"Error reconnecting to {target_mac}: {e}")
            return False

    def disconnect(self, mac_address: Optional[str] = None) -> bool:
        """
        Disconnect from a Bluetooth device.

        Args:
            mac_address: MAC address to disconnect from. If None, uses last known device.

        Returns:
            True if disconnection successful, False otherwise
        """
        # Use provided MAC or fall back to last known device
        target_mac = mac_address or self._last_known_device

        if not target_mac:
            self.logger.error("No MAC address provided and no last known device")
            return False

        try:
            self.logger.info(f"Attempting to disconnect from {target_mac}")

            # Run disconnect command
            output = self._run_bluetoothctl_command(f"disconnect {target_mac}", timeout=10)

            # Check if disconnection was successful
            if "successful" in output.lower() or "disconnected" in output.lower():
                self.logger.info(f"Successfully disconnected from {target_mac}")
                return True
            else:
                self.logger.warning(f"Disconnection may have failed: {output}")
                return False

        except Exception as e:
            self.logger.error(f"Error disconnecting from {target_mac}: {e}")
            return False
