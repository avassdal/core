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

        # Test connection
        netio_device = Netio(
            url, data.get(CONF_USERNAME, ""), data.get(CONF_PASSWORD, "")
        )

        # Try to get device info to verify connection
        device_info = netio_device.get_device_info()

        if not device_info:
            _raise_connection_error()

        return {"title": f"Netio {data[CONF_HOST]}"}

    except Exception as exc:
        _LOGGER.error("Unable to connect to Netio device: %s", exc)
        raise ConnectionError("Failed to connect to Netio device") from exc


class NetioConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Netio."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        if user_input is None:
            return self.async_show_form(
                step_id="user", data_schema=STEP_USER_DATA_SCHEMA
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
            step_id="user", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )
