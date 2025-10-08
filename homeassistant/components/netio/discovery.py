"""Netio device discovery via UDP broadcast."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import socket
import struct
from typing import Any

from homeassistant.components import network
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

# Netio UDP Discovery Protocol Constants
DISCOVER_MESSAGE = bytes.fromhex("01ec00")  # Discovery broadcast message
DISCOVER_PORT = 62387  # Port to send discovery to
LISTEN_PORT = 62386  # Port to listen for responses on

# Netio discovery protocol field types
FIELD_TYPES = {
    0x01: "HOSTNAME",
    0x02: "MAC",
    0x03: "IP_ADDRESS",
    0x04: "GATEWAY",
    0x05: "PRODUCT",
    0x06: "FIRMWARE_MAJOR",
    0x07: "FIRMWARE_MINOR",
    0x08: "FIRMWARE_BUILD",
    0x09: "PRETTY_PLATFORM_NAME",
    0x0A: "PLATFORM_NAME",
    0x0B: "PLATFORM_VERSION",
    0x0C: "PLATFORM_BUILD",
    0x0D: "SOCKET_COUNT",
    0x0E: "SUBNET_MASK",
    0x0F: "DNS",
    0x12: "BOOTLOADER_VERSION",
    0x13: "OEM_ID",
}

# Device type mapping (model -> outlet count)
DEVICE_OUTLETS = {
    "NETIO 4": 4,
    "NETIO 4All": 4,
    "NETIO 4C": 4,
    "NETIO PowerPDU 4C": 4,
    "NETIO PowerPDU 8QS": 8,
    "NETIO PowerPDU 4KS": 4,
    "NETIO PowerBOX 3Px": 3,
    "NETIO PowerBOX 4Kx": 4,
    "NETIO PowerCable REST 101x": 1,
    "NETIO PowerCable Modbus 101x": 1,
    "NETIO PowerDIN 4PX": 4,
}


def get_outlet_count(model: str) -> int:
    """Get number of outlets for a device model."""
    # Try exact match first
    if model in DEVICE_OUTLETS:
        return DEVICE_OUTLETS[model]

    # Try partial matches for variations
    for device_model, outlets in DEVICE_OUTLETS.items():
        if device_model.lower() in model.lower():
            return outlets

    # Default to 4 outlets if unknown
    return 4


def get_device_name(hostname: str, model: str, ip: str) -> str:
    """Generate a display name for the device."""
    if hostname and hostname != ip:
        return hostname
    if model:
        return f"Netio {model}"
    return f"Netio {ip}"


class NetioDiscovery:
    """Handle Netio UDP discovery protocol."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize discovery."""
        self.hass = hass
        self.discovered_devices: list[dict[str, Any]] = []

    async def discover_devices(self, timeout: int = 3) -> list[dict[str, Any]]:
        """Discover Netio devices on the network."""
        devices: list[dict[str, Any]] = []

        _LOGGER.info("Starting Netio device discovery with %d second timeout", timeout)

        try:
            adapters = await network.async_get_adapters(self.hass)
            if not adapters:
                _LOGGER.warning("No network adapters found for discovery")
                return devices

            _LOGGER.info("Found %d network adapters for discovery", len(adapters))
            broadcast_addresses = []

            # Calculate broadcast addresses for each adapter using HA network API
            for adapter in adapters:
                if not adapter["enabled"]:
                    continue

                for ip_info in adapter["ipv4"]:
                    try:
                        local_ip = ip_info["address"]
                        network_prefix = ip_info["network_prefix"]
                        ip_net = ipaddress.ip_network(
                            f"{local_ip}/{network_prefix}", False
                        )
                        broadcast_addr = str(ip_net.broadcast_address)
                        if broadcast_addr not in broadcast_addresses:
                            broadcast_addresses.append(broadcast_addr)
                            _LOGGER.debug(
                                "Adding broadcast address: %s from adapter %s",
                                broadcast_addr,
                                adapter["name"],
                            )
                    except (ValueError, ipaddress.AddressValueError) as exc:
                        _LOGGER.debug(
                            "Error calculating broadcast for %s: %s", local_ip, exc
                        )

            if not broadcast_addresses:
                _LOGGER.warning("No valid broadcast addresses found")
                return devices

            _LOGGER.info(
                "Sending broadcasts to %d addresses: %s",
                len(broadcast_addresses),
                broadcast_addresses,
            )

            # Start listening for responses first
            devices = await self._discover_with_asyncio(broadcast_addresses, timeout)

        except (TimeoutError, OSError) as exc:
            _LOGGER.error("Error during Netio device discovery: %s", exc)

        _LOGGER.info("Discovery completed, found %d total devices", len(devices))
        return devices

    async def _discover_with_asyncio(
        self, broadcast_addresses: list[str], timeout: int
    ) -> list[dict[str, Any]]:
        """Use executor jobs for UDP discovery."""
        devices: list[dict[str, Any]] = []

        try:
            # Use executor jobs for socket operations to avoid DNS resolution issues
            # Create listener socket
            def create_listener():
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("", LISTEN_PORT))
                sock.settimeout(0.1)
                return sock

            listen_sock = await asyncio.get_event_loop().run_in_executor(
                None, create_listener
            )
            _LOGGER.debug("Created UDP listener on port %d", LISTEN_PORT)

            # Send discovery broadcasts
            for broadcast_addr in broadcast_addresses:
                try:

                    def send_broadcast(broadcast_address: str) -> None:
                        send_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                        send_sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                        send_sock.sendto(
                            DISCOVER_MESSAGE, (broadcast_address, DISCOVER_PORT)
                        )
                        send_sock.close()

                    await asyncio.get_event_loop().run_in_executor(
                        None, send_broadcast, broadcast_addr
                    )
                    _LOGGER.debug(
                        "Sent discovery to %s:%d", broadcast_addr, DISCOVER_PORT
                    )

                except OSError as err:
                    _LOGGER.debug(
                        "Failed to send discovery to %s: %s", broadcast_addr, err
                    )

            # Listen for responses
            end_time = asyncio.get_event_loop().time() + timeout

            while asyncio.get_event_loop().time() < end_time:
                try:

                    def recv_response():
                        try:
                            return listen_sock.recvfrom(1024)
                        except TimeoutError:
                            return None, None

                    data, addr = await asyncio.get_event_loop().run_in_executor(
                        None, recv_response
                    )

                    if data and addr:
                        _LOGGER.debug(
                            "Received response from %s: %s", addr[0], data.hex()
                        )
                        device_info = self._parse_discovery_response(data, addr[0])
                        if device_info:
                            # Check for duplicates by IP
                            if not any(d["ip"] == device_info["ip"] for d in devices):
                                devices.append(device_info)
                                _LOGGER.info("Discovered device: %s", device_info)

                except OSError as err:
                    _LOGGER.debug("Error receiving discovery data: %s", err)

                await asyncio.sleep(0.1)

            listen_sock.close()

        except OSError as err:
            _LOGGER.error("Error in executor-based discovery: %s", err)

        return devices

    def _parse_discovery_response(
        self, data: bytes, source_ip: str
    ) -> dict[str, Any] | None:
        """Parse UDP discovery response packet."""
        try:
            if len(data) < 3:
                return None

            # Check response header (0x02 + magic bytes)
            if data[0] != 0x02:
                return None

            device_info = {
                "ip": source_ip,
                "raw_data": data.hex(),
            }

            # Parse fields starting from position 3
            pos = 3
            while pos < len(data) - 1:  # Need at least field type + length
                try:
                    field_type = data[pos]
                    field_length = data[pos + 1]

                    # Check if we have enough data for this field
                    if pos + 2 + field_length > len(data):
                        break

                    field_data = data[pos + 2 : pos + 2 + field_length]

                    field_name = FIELD_TYPES.get(
                        field_type, f"UNKNOWN_{field_type:02X}"
                    )

                    # Parse field data based on type
                    if field_type in [
                        0x01,
                        0x05,
                        0x09,
                        0x0A,
                        0x0B,
                        0x0C,
                        0x12,
                        0x13,
                    ]:  # ASCII fields
                        try:
                            device_info[field_name.lower()] = field_data.decode(
                                "ascii"
                            ).strip()
                        except UnicodeDecodeError:
                            device_info[field_name.lower()] = field_data.hex()
                    elif field_type == 0x02:  # MAC address
                        device_info[field_name.lower()] = ":".join(
                            f"{b:02x}" for b in field_data
                        )
                    elif field_type in [0x03, 0x04, 0x0E, 0x0F]:  # IP addresses
                        if field_length == 4:
                            device_info[field_name.lower()] = ".".join(
                                str(b) for b in field_data
                            )
                    elif field_type in [0x06, 0x07, 0x08, 0x0D]:  # Single byte integers
                        if field_length == 1:
                            device_info[field_name.lower()] = str(field_data[0])
                    else:
                        # Unknown field, store as hex
                        device_info[field_name.lower()] = field_data.hex()

                    pos += 2 + field_length

                except (IndexError, struct.error) as err:
                    _LOGGER.debug("Error parsing field at position %d: %s", pos, err)
                    break

            # Enhance device info
            self._enhance_device_info(device_info)

        except (IndexError, struct.error, UnicodeDecodeError) as err:
            _LOGGER.debug("Failed to parse discovery response: %s", err)
            return None
        else:
            return device_info

    def _enhance_device_info(self, device_info: dict[str, Any]) -> None:
        """Enhance device info with derived information."""
        # Determine device model name
        product = device_info.get("product", "")
        pretty_name = device_info.get("pretty_platform_name", "")
        hostname = device_info.get("hostname", "")

        # Use the most descriptive name available
        device_name = pretty_name or hostname or f"Netio {device_info['ip']}"
        device_info["display_name"] = device_name

        # Determine outlet count
        if pretty_name:
            device_info["outlet_count"] = DEVICE_OUTLETS.get(pretty_name, 4)
        elif product:
            device_info["outlet_count"] = DEVICE_OUTLETS.get(product, 4)
        else:
            device_info["outlet_count"] = 4  # Default

        # Set device type info
        if pretty_name:
            device_info["model"] = pretty_name
        elif product:
            device_info["model"] = product
        else:
            device_info["model"] = "Unknown Netio Device"

        # Create unique identifier
        mac = device_info.get("mac", "")
        if mac:
            device_info["unique_id"] = mac.replace(":", "").lower()
        else:
            device_info["unique_id"] = device_info["ip"].replace(".", "_")
