"""Test the Netio sensor platform."""

from __future__ import annotations

from unittest.mock import Mock, patch

import pytest

from homeassistant.components.sensor import DOMAIN as SENSOR_DOMAIN
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from tests.common import MockConfigEntry


@pytest.fixture
def mock_netio_device():
    """Create a mock Netio device with realistic OUTPUT objects."""
    mock_device = Mock()
    mock_device.Model = "NETIO 4C"
    mock_device.Version = "3.4.0"
    mock_device.DeviceName = "NETIO 4C"
    mock_device.SerialNumber = "ABC123456789"
    mock_device.NumOutputs = 4

    # Create mock OUTPUT objects that match real PyNetio structure
    # Using realistic values from real device (Current in milliamps)
    mock_outputs = []
    outputs_data = [
        {
            "ID": 1,
            "Name": "out_1",
            "State": 1,
            "Action": 1,
            "Delay": 500,
            "Current": 0,
            "PowerFactor": 0.0,
            "Load": 0,
            "Energy": 13346833,
        },
        {
            "ID": 2,
            "Name": "out_2",
            "State": 0,
            "Action": 0,
            "Delay": 500,
            "Current": 2150,
            "PowerFactor": 1.0,
            "Load": 495,
            "Energy": 2311032,
        },
        {
            "ID": 3,
            "Name": "out_3",
            "State": 1,
            "Action": 1,
            "Delay": 500,
            "Current": 8610,
            "PowerFactor": 1.0,
            "Load": 2062,
            "Energy": 11387035,
        },
        {
            "ID": 4,
            "Name": "out_4",
            "State": 1,
            "Action": 1,
            "Delay": 500,
            "Current": 11540,
            "PowerFactor": 1.0,
            "Load": 2768,
            "Energy": 21077736,
        },
    ]

    for data in outputs_data:
        mock_output = Mock()
        for key, value in data.items():
            setattr(mock_output, key, value)
        # Add Voltage attribute (not present in basic devices but needed for our sensors)
        mock_output.Voltage = (
            None  # Basic devices return None, coordinator adds default
        )
        mock_outputs.append(mock_output)
    mock_device.get_outputs.return_value = mock_outputs
    mock_device.set_output = Mock()

    return mock_device


async def test_sensor_setup(hass: HomeAssistant, mock_netio_device) -> None:
    """Test sensor platform setup."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "test-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
            "use_https": False,
            "port": 80,
        },
        entry_id="test_netio_sensor",
    )
    config_entry.add_to_hass(hass)

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        # Setup integration
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        # Check that sensor entities were created
        entity_registry = er.async_get(hass)
        sensor_entities = [
            entry
            for entry in entity_registry.entities.values()
            if entry.domain == SENSOR_DOMAIN
            and entry.config_entry_id == config_entry.entry_id
        ]

        # Should have 5 sensor types × 4 outlets = 20 sensor entities
        assert len(sensor_entities) == 20

        # Verify sensor entity naming pattern
        sensor_types = ["Current", "Voltage", "Load", "PowerFactor", "Energy"]
        for outlet in range(1, 5):
            for sensor_type in sensor_types:
                expected_unique_id = f"test-device.local_{outlet}_{sensor_type}"
                matching_entities = [
                    e for e in sensor_entities if e.unique_id == expected_unique_id
                ]
                assert len(matching_entities) == 1, (
                    f"Expected sensor {expected_unique_id} not found"
                )

        # Cleanup
        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_sensor_values_with_mock_data(
    hass: HomeAssistant, mock_netio_device
) -> None:
    """Test sensor values with mock device data."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "test-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
            "use_https": False,
            "port": 80,
        },
        entry_id="test_netio_sensor_values",
    )

    config_entry.add_to_hass(hass)

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        # Setup integration
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        # Test specific sensor values
        # Outlet 2 Current sensor should show 2.15 A (2150 mA converted)
        current_sensor = hass.states.get(
            "sensor.netio_test_device_local_outlet_2_current"
        )
        assert current_sensor is not None
        assert float(current_sensor.state) == 2.15
        assert current_sensor.attributes["unit_of_measurement"] == "A"

        # Outlet 2 Load sensor should show 495 W
        load_sensor = hass.states.get("sensor.netio_test_device_local_outlet_2_power")
        assert load_sensor is not None
        assert float(load_sensor.state) == 495
        assert load_sensor.attributes["unit_of_measurement"] == "W"

        # Outlet 3 PowerFactor sensor should show 1.0
        pf_sensor = hass.states.get(
            "sensor.netio_test_device_local_outlet_3_power_factor"
        )
        assert pf_sensor is not None
        assert float(pf_sensor.state) == 1.0

        # Outlet 1 Energy sensor should show 13346833 Wh
        energy_sensor = hass.states.get(
            "sensor.netio_test_device_local_outlet_1_energy"
        )
        assert energy_sensor is not None
        assert float(energy_sensor.state) == 13346833
        assert energy_sensor.attributes["unit_of_measurement"] == "Wh"

        # Cleanup
        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_sensor_availability(hass: HomeAssistant) -> None:
    """Test sensor availability when device is unavailable."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "invalid-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
        },
        entry_id="test_netio_sensor_unavailable",
    )

    config_entry.add_to_hass(hass)

    # Mock device initialization failure
    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        side_effect=Exception("Connection failed"),
    ):
        # Setup should handle unavailable device gracefully
        result = await hass.config_entries.async_setup(config_entry.entry_id)
        assert result is True  # Setup succeeds but coordinator will be unavailable
        await hass.async_block_till_done()

        # Check sensor entities are created but unavailable
        entity_registry = er.async_get(hass)
        sensor_entities = [
            entry
            for entry in entity_registry.entities.values()
            if entry.domain == SENSOR_DOMAIN
            and entry.config_entry_id == config_entry.entry_id
        ]

        assert len(sensor_entities) == 20  # Still creates entities

        # All sensors should be unavailable
        for entity in sensor_entities:
            state = hass.states.get(entity.entity_id)
            assert state is not None
            assert state.state == "unavailable"

        # Cleanup
        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_sensor_invalid_data_handling(
    hass: HomeAssistant, mock_netio_device
) -> None:
    """Test sensor handling of invalid data from device."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "test-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
        },
        entry_id="test_netio_sensor_invalid",
    )

    config_entry.add_to_hass(hass)

    # Mock device to return invalid/empty data
    mock_netio_device.get_outputs.return_value = []

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        # Sensors should handle empty data gracefully
        current_sensor = hass.states.get(
            "sensor.netio_test_device_local_outlet_1_current"
        )
        assert current_sensor is not None
        # Should be unavailable when no data
        assert current_sensor.state in ("unavailable", "unknown")

        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_sensor_units_and_classes(hass: HomeAssistant, mock_netio_device) -> None:
    """Test that sensors have correct units and device classes."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "test-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
        },
        entry_id="test_netio_sensor_units",
    )

    config_entry.add_to_hass(hass)

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        # Test Current sensor
        current_sensor = hass.states.get(
            "sensor.netio_test_device_local_outlet_1_current"
        )
        assert current_sensor.attributes["unit_of_measurement"] == "A"
        assert current_sensor.attributes["device_class"] == "current"

        # Test Voltage sensor
        voltage_sensor = hass.states.get(
            "sensor.netio_test_device_local_outlet_1_voltage"
        )
        assert voltage_sensor.attributes["unit_of_measurement"] == "V"
        assert voltage_sensor.attributes["device_class"] == "voltage"

        # Test Power sensor
        power_sensor = hass.states.get("sensor.netio_test_device_local_outlet_1_power")
        assert power_sensor.attributes["unit_of_measurement"] == "W"
        assert power_sensor.attributes["device_class"] == "power"

        # Test Energy sensor
        energy_sensor = hass.states.get(
            "sensor.netio_test_device_local_outlet_1_energy"
        )
        assert energy_sensor.attributes["unit_of_measurement"] == "Wh"
        assert energy_sensor.attributes["device_class"] == "energy"

        # Test PowerFactor sensor
        pf_sensor = hass.states.get(
            "sensor.netio_test_device_local_outlet_1_power_factor"
        )
        assert pf_sensor.attributes["unit_of_measurement"] == "%"
        assert pf_sensor.attributes["device_class"] == "power_factor"

        await hass.config_entries.async_unload(config_entry.entry_id)
