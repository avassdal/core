"""Test the Netio coordinator."""

from __future__ import annotations

from unittest.mock import Mock, patch

import pytest

from homeassistant.components.netio.coordinator import NetioDataUpdateCoordinator
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed

# Mock device response data that matches real Netio device JSON API responses
MOCK_DEVICE_INFO = {
    "Model": "NETIO 4C",
    "Version": "3.4.0",
    "DeviceName": "myNetio4C",
    "NumOutputs": 4,
    "SerialNumber": "24050001",
}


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
            "Current": 0,
            "PowerFactor": 0.0,
            "Load": 0,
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


async def test_coordinator_setup_and_data_update(
    hass: HomeAssistant,
    mock_netio_device,
) -> None:
    """Test coordinator setup and data update."""
    coordinator = NetioDataUpdateCoordinator(
        hass=hass,
        host="test-device.local",
        username="admin",
        password="password",
        use_https=False,
        port=80,
    )

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        # Test setup
        await coordinator.async_setup()
        assert coordinator.netio_device is not None
        assert coordinator.device_info
        assert coordinator.device_info["identifiers"] == {
            ("netio", "test-device.local")
        }
        assert coordinator.device_info["name"] == "Netio test-device.local"
        assert coordinator.device_info["manufacturer"] == "Netio Products"
        assert coordinator.device_info["model"] == "NETIO 4C"
        assert coordinator.device_info["sw_version"] == "3.4.0"

        # Test data update
        await coordinator.async_refresh()
        assert coordinator.data is not None
        assert "outputs" in coordinator.data
        assert len(coordinator.data["outputs"]) == 4

        # Verify output data structure
        output = coordinator.data["outputs"][0]
        assert output["ID"] == 1
        assert output["State"] == 1
        assert output["Current"] == 0.0  # 0 mA converted to 0.0 A
        assert output["Load"] == 0
        assert output["Voltage"] == 230.0  # Default voltage

        # Test output with actual current
        output_3 = coordinator.data["outputs"][2]  # out_3 has 8610 mA
        assert output_3["Current"] == 8.61  # 8610 mA = 8.61 A


async def test_coordinator_set_output_operations(
    hass: HomeAssistant,
    mock_netio_device,
) -> None:
    """Test coordinator output control operations."""
    coordinator = NetioDataUpdateCoordinator(
        hass=hass,
        host="test-device.local",
        username="admin",
        password="password",
        use_https=False,
        port=80,
    )

    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        # Setup coordinator
        await coordinator.async_setup()
        assert coordinator.netio_device is not None

        # Test turning output on
        await coordinator.async_set_output(1, True)
        mock_netio_device.set_output.assert_called_with(1, mock_netio_device.ACTION.ON)

        # Test turning output off
        await coordinator.async_set_output(2, False)
        mock_netio_device.set_output.assert_called_with(2, mock_netio_device.ACTION.OFF)


async def test_coordinator_error_handling(hass: HomeAssistant) -> None:
    """Test coordinator error handling."""
    coordinator = NetioDataUpdateCoordinator(
        hass=hass,
        host="invalid-host.local",
        username="admin",
        password="password",
        use_https=False,
        port=80,
    )

    # Mock Netio constructor to raise exception
    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        side_effect=Exception("Connection failed"),
    ):
        await coordinator.async_setup()
        # Should handle error gracefully
        assert coordinator.netio_device is None
        assert coordinator.device_info["name"] == "Netio invalid-host.local"


async def test_coordinator_update_failed(
    hass: HomeAssistant, mock_netio_device
) -> None:
    """Test coordinator handling of update failures."""
    coordinator = NetioDataUpdateCoordinator(
        hass=hass,
        host="test-device.local",
        username="admin",
        password="password",
        use_https=False,
        port=80,
    )

    # Setup coordinator normally
    with patch(
        "homeassistant.components.netio.coordinator.Netio",
        return_value=mock_netio_device,
    ):
        await coordinator.async_setup()
        assert coordinator.netio_device is not None

        # Make get_outputs fail
        mock_netio_device.get_outputs.side_effect = Exception("Device offline")

        # Update should raise UpdateFailed
        with pytest.raises(UpdateFailed):
            await coordinator._async_update_data()


async def test_coordinator_uninitialized_device(hass: HomeAssistant) -> None:
    """Test coordinator behavior with uninitialized device."""
    coordinator = NetioDataUpdateCoordinator(
        hass=hass,
        host="test-device.local",
        username="admin",
        password="password",
        use_https=False,
        port=80,
    )

    # Don't call async_setup, so netio_device remains None

    # Update should return empty data when device not initialized
    data = await coordinator._async_update_data()
    assert data == {"outputs": []}

    # Set output should raise UpdateFailed
    with pytest.raises(UpdateFailed, match="Netio device not initialized"):
        await coordinator.async_set_output(1, True)


async def test_coordinator_url_construction(hass: HomeAssistant) -> None:
    """Test URL construction for different configurations."""
    # HTTPS with default port
    coordinator_https = NetioDataUpdateCoordinator(
        hass=hass,
        host="192.168.1.100",
        username="admin",
        password="password",
        use_https=True,
        port=443,
    )
    assert coordinator_https.url == "https://192.168.1.100/netio.json"

    # HTTP with custom port
    coordinator_custom = NetioDataUpdateCoordinator(
        hass=hass,
        host="192.168.1.100",
        username="admin",
        password="password",
        use_https=False,
        port=8080,
    )
    assert coordinator_custom.url == "http://192.168.1.100:8080/netio.json"
