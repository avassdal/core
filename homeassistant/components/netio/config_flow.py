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

        # Get credentials
        username = data.get(CONF_USERNAME, "")
        password = data.get(CONF_PASSWORD, "")

        # PyNetio library requires authentication - use read-only if no credentials provided
        # For write operations, proper auth_rw credentials must be configured
        if username or password:
            auth_tuple = (username, password)
        else:
            # Use empty credentials for read-only access (some devices allow this)
            auth_tuple = ("", "")

        # Test connection in executor to avoid blocking calls
        # Use auth_rw parameter for read-write authentication
        netio_device = await hass.async_add_executor_job(
            lambda: Netio(url, auth_rw=auth_tuple, timeout=10)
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
