"""DataUpdateCoordinator for Netio power devices."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from Netio import Netio

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=10)


class NetioDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Class to manage fetching Netio data from the device."""

    def __init__(
        self,
        hass: HomeAssistant,
        host: str,
        username: str,
        password: str,
        use_https: bool = False,
        port: int | None = None,
    ) -> None:
        """Initialize the coordinator."""
        self.host = host
        self.username = username
        self.password = password
        self.use_https = use_https
        self.port = port or (443 if use_https else 80)

        # Build the JSON API URL
        protocol = "https" if use_https else "http"
        port_str = f":{self.port}" if self.port not in (80, 443) else ""
        self.url = f"{protocol}://{host}{port_str}/netio.json"

        self.netio_device: Netio | None = None
        # Always provide fallback device info for device registry
        self.device_info: dict[str, Any] = {
            "identifiers": {("netio", self.host)},
            "name": f"Netio {self.host}",
            "manufacturer": "Netio Products",
            "configuration_url": self.url.replace("/netio.json", ""),
        }

        super().__init__(
            hass,
            _LOGGER,
            name="Netio",
            update_interval=SCAN_INTERVAL,
        )

    async def async_setup(self) -> None:
        """Set up the Netio device connection."""
        try:
            # Create Netio device instance
            self.netio_device = await self.hass.async_add_executor_job(
                self._create_netio_device
            )

            # Get initial device info for device registry
            await self._async_get_device_info()

        except (OSError, ConnectionError, ValueError, ImportError) as err:
            _LOGGER.error("Failed to connect to Netio device at %s: %s", self.url, err)
            self.netio_device = None
            # Don't raise ConfigEntryNotReady - let the integration load but mark as unavailable

    def _create_netio_device(self) -> Netio:
        """Create and initialize Netio device (run in executor)."""
        return Netio(
            self.url,
            auth_rw=(self.username, self.password),
            timeout=10,
        )

    async def _async_get_device_info(self) -> None:
        """Get device information for device registry."""
        if not self.netio_device:
            return

        try:
            # Get device info from the JSON API
            device_data = await self.hass.async_add_executor_job(self._get_device_data)

            self.device_info = {
                "identifiers": {("netio", self.host)},
                "name": f"Netio {self.host}",
                "manufacturer": "Netio Products",
                "model": device_data.get("Model", "Unknown"),
                "sw_version": device_data.get("Version", "Unknown"),
                "hw_version": device_data.get("DeviceName", "Unknown"),
                "configuration_url": self.url.replace("/netio.json", ""),
            }

        except (AttributeError, KeyError, TypeError) as err:
            _LOGGER.warning("Could not get device info: %s", err)
            # Fallback device info
            self.device_info = {
                "identifiers": {("netio", self.host)},
                "name": f"Netio {self.host}",
                "manufacturer": "Netio Products",
                "configuration_url": self.url.replace("/netio.json", ""),
            }

    def _get_device_data(self) -> dict[str, Any]:
        """Get device data from Netio device (run in executor)."""
        if not self.netio_device:
            return {}

        # The device should have attributes with device info
        # This depends on the specific Netio library implementation
        device_attrs = {}

        # Try to get common device attributes
        for attr in ("Model", "Version", "DeviceName", "SerialNumber"):
            if hasattr(self.netio_device, attr):
                device_attrs[attr] = getattr(self.netio_device, attr)

        return device_attrs

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch data from API endpoint."""
        if not self.netio_device:
            # Return empty data to indicate device unavailable
            return {"outputs": []}

        try:
            # Get OUTPUT objects from device
            outputs = await self.hass.async_add_executor_job(
                self.netio_device.get_outputs
            )

            # Convert OUTPUT objects to dictionaries for consistent access
            outputs_data = []
            for output in outputs:
                # Convert current from milliamps to amps for sensor compatibility
                current_ma = getattr(output, "Current", None)
                current_a = current_ma / 1000.0 if current_ma is not None else None

                output_dict = {
                    "ID": getattr(output, "ID", None),
                    "Name": getattr(output, "Name", None),
                    "State": getattr(output, "State", None),
                    "Current": current_a,
                    "Load": getattr(output, "Load", None),
                    "PowerFactor": getattr(output, "PowerFactor", None),
                    "Energy": getattr(output, "Energy", None),
                    "Voltage": 230.0,  # Default voltage (basic devices don't provide this)
                }
                outputs_data.append(output_dict)

        except Exception as err:
            _LOGGER.error("Error fetching data from Netio device: %s", err)
            raise UpdateFailed(f"Error fetching data: {err}") from err
        else:
            return {"outputs": outputs_data}

    async def async_set_output(self, outlet: int, state: bool) -> None:
        """Set output state."""
        if not self.netio_device:
            raise UpdateFailed("Netio device not initialized")

        try:
            await self.hass.async_add_executor_job(
                self.netio_device.set_output,
                outlet,
                self.netio_device.ACTION.ON if state else self.netio_device.ACTION.OFF,
            )

            # Request immediate data refresh after state change
            await self.async_request_refresh()

        except Exception as err:
            _LOGGER.error("Error setting output %s to %s: %s", outlet, state, err)
            raise UpdateFailed(f"Error setting output: {err}") from err
