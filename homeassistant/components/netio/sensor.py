"""Support for Netio power monitoring sensors."""

from __future__ import annotations

import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import NetioDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

SENSOR_TYPES: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key="Current",
        name="Current",
        device_class=SensorDeviceClass.CURRENT,
        native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=3,
    ),
    SensorEntityDescription(
        key="Energy",
        name="Energy",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
    ),
    SensorEntityDescription(
        key="Load",
        name="Power",
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    SensorEntityDescription(
        key="PowerFactor",
        name="Power Factor",
        device_class=SensorDeviceClass.POWER_FACTOR,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    SensorEntityDescription(
        key="Voltage",
        name="Voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Netio sensor entities from a config entry."""
    coordinator: NetioDataUpdateCoordinator = hass.data["netio"][entry.entry_id]

    # Get number of outputs from the device data or use default
    num_outlets = 4  # Default for most Netio devices
    if coordinator.data and "outputs" in coordinator.data:
        outputs = coordinator.data["outputs"]
        if isinstance(outputs, list) and len(outputs) > 0:
            num_outlets = len(outputs)
        # If outputs is empty list, still use default of 4

    # Create sensor entities for each outlet and each sensor type
    entities = [
        NetioSensorEntity(
            coordinator=coordinator,
            description=description,
            outlet=outlet,
        )
        for outlet in range(1, num_outlets + 1)
        for description in SENSOR_TYPES
    ]

    async_add_entities(entities)


class NetioSensorEntity(CoordinatorEntity[NetioDataUpdateCoordinator], SensorEntity):
    """Representation of a Netio sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: NetioDataUpdateCoordinator,
        description: SensorEntityDescription,
        outlet: int,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self.outlet = outlet
        self._attr_unique_id = f"{coordinator.host}_{outlet}_{description.key}"
        self._attr_name = f"Outlet {outlet} {description.name}"

        # Link to device
        self._attr_device_info = coordinator.device_info  # type: ignore[assignment]

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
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

            if not isinstance(outlet_data, dict):
                return None

            # Get the sensor value
            value = outlet_data.get(self.entity_description.key)

            # Convert to appropriate type
            if value is not None:
                try:
                    return float(value)
                except (ValueError, TypeError):
                    _LOGGER.warning(
                        "Could not convert %s value %s to float for outlet %s",
                        self.entity_description.key,
                        value,
                        self.outlet,
                    )
                    return None

        except (IndexError, KeyError, TypeError) as err:
            _LOGGER.debug(
                "Error getting %s for outlet %s: %s",
                self.entity_description.key,
                self.outlet,
                err,
            )

        return None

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
