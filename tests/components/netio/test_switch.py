"""Test the Netio switch platform."""

from __future__ import annotations

from unittest.mock import Mock, patch

import pytest

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import (
    CONF_HOST,
    CONF_PASSWORD,
    CONF_USERNAME,
    STATE_OFF,
    STATE_ON,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from tests.common import MockConfigEntry

# Mock device response data that matches real Netio device JSON API responses
MOCK_DEVICE_INFO = {
    "Model": "NETIO 4C",
    "Version": "3.4.0",
    "DeviceName": "myNetio4C",
    "NumOutputs": 4,
    "SerialNumber": "24050001",
}

MOCK_OUTPUTS_DATA = [
    {
        "ID": 1,
        "Name": "Output 1",
        "State": 1,
        "Action": 6,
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
        "State": 0,
        "Action": 0,
        "Delay": 500,
        "Current": 11540,
        "PowerFactor": 1.0,
        "Load": 2768,
        "Energy": 21077736,
    },
]


@pytest.fixture
def mock_netio_device():
    """Create a mock Netio device with realistic OUTPUT objects."""
    mock_device = Mock()
    mock_device.Model = "NETIO 4C"
    mock_device.Version = "3.4.0"
    mock_device.DeviceName = "myNetio4C"
    mock_device.SerialNumber = "24050001"
    mock_device.NumOutputs = 4

    # Create mock OUTPUT objects that match real PyNetio structure
    mock_outputs = []
    for data in MOCK_OUTPUTS_DATA:
        mock_output = Mock()
        # Set attributes with actual values, not Mock objects
        mock_output.ID = data["ID"]
        mock_output.Name = data["Name"]
        mock_output.State = data["State"]
        mock_output.Action = data.get("Action", 0)
        mock_output.Delay = data.get("Delay", 500)
        mock_output.Current = data.get("Current", 0)
        mock_output.PowerFactor = data.get("PowerFactor", 0.0)
        mock_output.Load = data.get("Load", 0)
        mock_output.Energy = data.get("Energy", 0)
        # Add Voltage attribute (not present in basic devices but needed for sensors)
        mock_output.Voltage = (
            None  # Basic devices return None, coordinator adds default
        )
        mock_outputs.append(mock_output)

    mock_device.get_outputs.return_value = mock_outputs
    mock_device.set_output = Mock()

    return mock_device


async def test_switch_setup(hass: HomeAssistant, mock_netio_device) -> None:
    """Test switch platform setup."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "test-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
            "use_https": False,
            "port": 80,
        },
        entry_id="test_netio_switch",
    )

    config_entry.add_to_hass(hass)

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        # Setup integration
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        # Check that switch entities were created
        entity_registry = er.async_get(hass)
        switch_entities = [
            entry
            for entry in entity_registry.entities.values()
            if entry.domain == SWITCH_DOMAIN
            and entry.config_entry_id == config_entry.entry_id
        ]

        # Should have 4 switch entities (one for each outlet)
        assert len(switch_entities) == 4

        # Verify switch entity naming pattern
        for outlet in range(1, 5):
            expected_unique_id = f"test-device.local_{outlet}_switch"
            matching_entities = [
                e for e in switch_entities if e.unique_id == expected_unique_id
            ]
            assert len(matching_entities) == 1, (
                f"Expected switch {expected_unique_id} not found"
            )

        # Cleanup
        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_switch_states_with_mock_data(
    hass: HomeAssistant, mock_netio_device
) -> None:
    """Test switch states with mock device data."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "test-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
            "use_https": False,
            "port": 80,
        },
        entry_id="test_netio_switch_states",
    )

    config_entry.add_to_hass(hass)

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        # Setup integration
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        # Check switch states match mock data
        # Outlet 1 should be ON (State: 1)
        switch_1 = hass.states.get("switch.netio_test_device_local_outlet_1")
        assert switch_1 is not None
        assert switch_1.state == STATE_ON

        # Outlet 2 should be OFF (State: 0)
        switch_2 = hass.states.get("switch.netio_test_device_local_outlet_2")
        assert switch_2 is not None
        assert switch_2.state == STATE_OFF

        # Outlet 3 should be ON (State: 1)
        switch_3 = hass.states.get("switch.netio_test_device_local_outlet_3")
        assert switch_3 is not None
        assert switch_3.state == STATE_ON

        # Outlet 4 should be OFF (State: 0)
        switch_4 = hass.states.get("switch.netio_test_device_local_outlet_4")
        assert switch_4 is not None
        assert switch_4.state == STATE_OFF

        # Cleanup
        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_switch_control_operations(
    hass: HomeAssistant, mock_netio_device
) -> None:
    """Test switch control operations."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "test-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
            "use_https": False,
            "port": 80,
        },
        entry_id="test_netio_switch_control",
    )

    config_entry.add_to_hass(hass)

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        # Setup integration
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()

        # Mock the coordinator's async_set_output method to track calls
        with patch(
            "homeassistant.components.netio.coordinator.NetioDataUpdateCoordinator.async_set_output"
        ) as mock_set_output:
            # Test turn on outlet 1
            await hass.services.async_call(
                SWITCH_DOMAIN,
                "turn_on",
                {"entity_id": "switch.netio_test_device_local_outlet_1"},
                blocking=True,
            )
            mock_set_output.assert_called_with(1, True)

            # Test turn off outlet 2
            await hass.services.async_call(
                SWITCH_DOMAIN,
                "turn_off",
                {"entity_id": "switch.netio_test_device_local_outlet_2"},
                blocking=True,
            )
            mock_set_output.assert_called_with(2, False)

        # Cleanup
        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_switch_availability(hass: HomeAssistant) -> None:
    """Test switch availability when device is unavailable."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "invalid-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
        },
        entry_id="test_netio_switch_unavailable",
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

        # Check switch entities are created but unavailable
        entity_registry = er.async_get(hass)
        switch_entities = [
            entry
            for entry in entity_registry.entities.values()
            if entry.domain == SWITCH_DOMAIN
            and entry.config_entry_id == config_entry.entry_id
        ]

        assert len(switch_entities) == 4  # Still creates entities

        # All switches should be unavailable
        for entity in switch_entities:
            state = hass.states.get(entity.entity_id)
            assert state is not None
            assert state.state == "unavailable"

        # Cleanup
        await hass.config_entries.async_unload(config_entry.entry_id)


async def test_switch_invalid_data_handling(
    hass: HomeAssistant, mock_netio_device
) -> None:
    """Test switch handling of invalid data from device."""
    config_entry = MockConfigEntry(
        domain="netio",
        data={
            CONF_HOST: "test-device.local",
            CONF_USERNAME: "admin",
            CONF_PASSWORD: "password",
        },
        entry_id="test_netio_switch_invalid",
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

        # Switches should handle empty data gracefully
        switch_1 = hass.states.get("switch.netio_test_device_local_outlet_1")
        assert switch_1 is not None
        # Should be unavailable when no data
        assert switch_1.state in ("unavailable", "unknown")

        await hass.config_entries.async_unload(config_entry.entry_id)
