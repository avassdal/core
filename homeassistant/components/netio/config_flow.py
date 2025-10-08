"""Config flow for Netio integration."""

from __future__ import annotations

import logging
from typing import Any

from Netio import Netio
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .discovery import NetioDiscovery

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_USERNAME, default=""): str,
        vol.Optional(CONF_PASSWORD, default=""): str,
        vol.Optional(CONF_PORT, default=80): int,
        vol.Optional("use_https", default=False): bool,
    }
)


def _raise_connection_error() -> None:
    """Raise connection error for invalid device info."""
    raise ConnectionError("Unable to retrieve device information")


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the user input allows us to connect."""
    try:
        # Build URL
        protocol = "https" if data.get("use_https") else "http"
        port = data.get(CONF_PORT, 80)
        url = f"{protocol}://{data[CONF_HOST]}:{port}/netio.json"

        # Test connection in executor to avoid blocking calls
        netio_device = await hass.async_add_executor_job(
            Netio, url, data.get(CONF_USERNAME, ""), data.get(CONF_PASSWORD, "")
        )

        # Try to get outputs to verify connection
        outputs = await hass.async_add_executor_job(netio_device.get_outputs)

        if not outputs:
            _raise_connection_error()

        return {"title": f"Netio {data[CONF_HOST]}"}

    except Exception as exc:
        _LOGGER.error("Unable to connect to Netio device: %s", exc)
        raise ConnectionError("Failed to connect to Netio device") from exc


class NetioConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Netio."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize config flow."""
        self.discovered_devices: list[dict[str, Any]] = []
        self.discovered_device: dict[str, Any] = {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        return self.async_show_menu(
            step_id="user",
            menu_options={
                "discovery_scan": "Scan Network",
                "manual": "Manual Configuration",
            },
            description_placeholders={
                "name": "Netio Power Strip",
            },
        )

    async def async_step_discovery_scan(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle manual discovery scan step."""
        if user_input is None:
            # Start discovery
            discovery = NetioDiscovery(self.hass)
            self.discovered_devices = await discovery.discover_devices()

            if not self.discovered_devices:
                return self.async_show_form(
                    step_id="discovery",
                    errors={"base": "no_devices_found"},
                    description_placeholders={
                        "scan_info": "No Netio devices found on the network. Make sure devices are powered on and connected to the same network."
                    },
                )

            # Create device selection options
            device_options = {}
            for device in self.discovered_devices:
                display_name = f"{device['display_name']} ({device['ip']})"
                if device.get("model"):
                    display_name += f" - {device['model']}"
                device_options[device["ip"]] = display_name

            data_schema = vol.Schema(
                {
                    vol.Required("selected_device"): vol.In(device_options),
                }
            )

            return self.async_show_form(
                step_id="discovery",
                data_schema=data_schema,
                description_placeholders={
                    "scan_info": f"Found {len(self.discovered_devices)} device(s). Select one to add:"
                },
            )

        # Device selected
        selected_ip = user_input["selected_device"]
        selected_device = next(
            (d for d in self.discovered_devices if d["ip"] == selected_ip), None
        )

        if not selected_device:
            return self.async_abort(reason="device_not_found")

        # Create config entry with discovered device info
        device_config = {
            CONF_HOST: selected_device["ip"],
            CONF_USERNAME: "",  # Discovery doesn't provide auth info
            CONF_PASSWORD: "",
            CONF_PORT: 80,
            "use_https": False,
        }

        try:
            await validate_input(self.hass, device_config)
        except Exception:
            _LOGGER.exception("Failed to validate discovered device")
            return self.async_show_form(
                step_id="discovery",
                errors={"base": "cannot_connect"},
            )

        await self.async_set_unique_id(selected_device["ip"])
        self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=selected_device["display_name"], data=device_config
        )

    async def async_step_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle manual configuration step."""
        if user_input is None:
            return self.async_show_form(
                step_id="manual", data_schema=STEP_USER_DATA_SCHEMA
            )

        errors = {}

        try:
            info = await validate_input(self.hass, user_input)
        except Exception:
            _LOGGER.exception("Unexpected exception")
            errors["base"] = "cannot_connect"
        else:
            await self.async_set_unique_id(user_input[CONF_HOST])
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="manual", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def async_step_discovery(
        self, discovery_info: dict[str, Any]
    ) -> ConfigFlowResult:
        """Handle discovery from background scan."""
        # Check if already configured
        await self.async_set_unique_id(discovery_info["ip"])
        self._abort_if_unique_id_configured()

        # Set up the discovered device info for confirmation
        self.discovered_device = discovery_info

        # Show confirmation form
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={
                "name": discovery_info["display_name"],
                "ip": discovery_info["ip"],
                "model": discovery_info.get("model", "Unknown"),
            },
        )

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle discovery confirmation."""
        if user_input is None:
            return self.async_abort(reason="user_rejected")

        device_config = {
            CONF_HOST: self.discovered_device["ip"],
            CONF_USERNAME: "",
            CONF_PASSWORD: "",
            CONF_PORT: 80,
            "use_https": False,
        }

        try:
            await validate_input(self.hass, device_config)
        except Exception:
            _LOGGER.exception("Failed to connect to discovered device")
            return self.async_abort(reason="cannot_connect")

        return self.async_create_entry(
            title=self.discovered_device["display_name"],
            data=device_config,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of the integration."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is None:
            return self.async_abort(reason="reconfigure_failed")

        if user_input is None:
            # Show form with current values
            return self.async_show_form(
                step_id="reconfigure",
                data_schema=vol.Schema(
                    {
                        vol.Required(CONF_HOST, default=entry.data.get(CONF_HOST)): str,
                        vol.Optional(
                            CONF_USERNAME, default=entry.data.get(CONF_USERNAME, "")
                        ): str,
                        vol.Optional(
                            CONF_PASSWORD, default=entry.data.get(CONF_PASSWORD, "")
                        ): str,
                        vol.Optional(
                            CONF_PORT, default=entry.data.get(CONF_PORT, 80)
                        ): int,
                        vol.Optional(
                            "use_https", default=entry.data.get("use_https", False)
                        ): bool,
                    }
                ),
                description_placeholders={
                    "name": entry.title,
                },
            )

        errors = {}

        try:
            info = await validate_input(self.hass, user_input)
        except Exception:
            _LOGGER.exception("Unexpected exception during reconfiguration")
            errors["base"] = "cannot_connect"
        else:
            # Update the config entry with new data
            return self.async_update_reload_and_abort(
                entry,
                data=user_input,
                title=info["title"],
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=user_input.get(CONF_HOST)): str,
                    vol.Optional(
                        CONF_USERNAME, default=user_input.get(CONF_USERNAME, "")
                    ): str,
                    vol.Optional(
                        CONF_PASSWORD, default=user_input.get(CONF_PASSWORD, "")
                    ): str,
                    vol.Optional(CONF_PORT, default=user_input.get(CONF_PORT, 80)): int,
                    vol.Optional(
                        "use_https", default=user_input.get("use_https", False)
                    ): bool,
                }
            ),
            errors=errors,
            description_placeholders={
                "name": entry.title,
            },
        )
