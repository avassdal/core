"""Support for Netio power strip switches."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import NetioDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Netio switch entities from a config entry."""
    coordinator: NetioDataUpdateCoordinator = hass.data["netio"][entry.entry_id]

    # Get number of outputs from the device data or use default
    num_outlets = 4  # Default for most Netio devices
    if coordinator.data and "outputs" in coordinator.data:
        outputs = coordinator.data["outputs"]
        if isinstance(outputs, list) and len(outputs) > 0:
            num_outlets = len(outputs)
        # If outputs is empty list, still use default of 4

    # Create switch entities for each outlet
    entities = [
        NetioSwitchEntity(
            coordinator=coordinator,
            outlet=outlet,
        )
        for outlet in range(1, num_outlets + 1)
    ]

    async_add_entities(entities)


class NetioSwitchEntity(CoordinatorEntity[NetioDataUpdateCoordinator], SwitchEntity):
    """Representation of a Netio switch."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NetioDataUpdateCoordinator,
        outlet: int,
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator)
        self.outlet = outlet
        self._attr_unique_id = f"{coordinator.host}_{outlet}_switch"
        self._attr_name = f"Outlet {outlet}"

        # Link to device
        self._attr_device_info = coordinator.device_info  # type: ignore[assignment]

    @property
    def is_on(self) -> bool | None:
        """Return true if switch is on."""
        if not self.coordinator.data or "outputs" not in self.coordinator.data:
            return None

        outputs = self.coordinator.data["outputs"]

        # Handle different data structures that might be returned by the API
        try:
            if isinstance(outputs, list) and len(outputs) >= self.outlet:
                outlet_data = outputs[self.outlet - 1]  # 0-based indexing
            elif isinstance(outputs, dict):
                outlet_data = outputs.get(str(self.outlet)) or outputs.get(
                    f"output{self.outlet}"
                )
            else:
                return None

            if isinstance(outlet_data, dict):
                # Look for state/status indicators in the outlet data
                # Check for State first (case sensitive, from PyNetio OUTPUT objects)
                if "State" in outlet_data:
                    return bool(outlet_data["State"])
                if "state" in outlet_data:
                    return bool(outlet_data["state"])
                if "Output" in outlet_data:
                    return bool(outlet_data["Output"])
            elif isinstance(outlet_data, bool):
                return outlet_data

        except (IndexError, KeyError, TypeError) as err:
            _LOGGER.debug(
                "Error getting state for outlet %s: %s",
                self.outlet,
                err,
            )

        return None

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        await self.coordinator.async_set_output(self.outlet, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        await self.coordinator.async_set_output(self.outlet, False)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return (
            self.coordinator.netio_device is not None
            and self.coordinator.last_update_success
            and self.coordinator.data is not None
            and "outputs" in self.coordinator.data
            and len(self.coordinator.data["outputs"]) >= self.outlet
        )
