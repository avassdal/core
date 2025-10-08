# Netio Power Strip Integration for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/custom-components/hacs)

A Home Assistant integration for Netio power strips and smart outlets. Monitor power consumption, current, voltage, energy, and control outlets remotely.

## Features

- **Real-time monitoring**: Current, voltage, power, power factor, and energy consumption
- **Outlet control**: Turn outlets on/off remotely
- **Device discovery**: Automatic setup via config flow
- **Multiple devices**: Support for multiple Netio devices
- **Secure connection**: HTTPS support with authentication

## Supported Devices

- Netio 4C
- Netio 4All
- Netio 4 (and other compatible models with JSON API)

## Installation

### HACS (Recommended)

1. Make sure [HACS](https://hacs.xyz/) is installed
2. In HACS, go to "Integrations"
3. Click the three dots in the top right corner and select "Custom repositories"
4. Add this repository URL: `https://github.com/avassdal/core`
5. Select "Integration" as category
6. Click "ADD"
7. Search for "Netio" and install
8. Restart Home Assistant

### Manual Installation

1. Download the `netio` folder from this repository
2. Copy it to your `custom_components` directory in Home Assistant config
3. Restart Home Assistant

## Configuration

1. Go to **Settings** → **Devices & Services**
2. Click **Add Integration**
3. Search for "Netio" and select it
4. Enter your device details:
   - **Host**: IP address of your Netio device
   - **Username**: Device username (if authentication enabled)
   - **Password**: Device password (if authentication enabled)  
   - **Port**: Device port (default: 80)
   - **Use HTTPS**: Enable if your device supports HTTPS

## Entities Created

For each outlet, the integration creates:

### Sensors
- **Current** (A) - Real-time current draw
- **Voltage** (V) - Line voltage  
- **Power** (W) - Active power consumption
- **Power Factor** (%) - Power factor percentage
- **Energy** (Wh) - Total energy consumed

### Switches
- **Outlet Switch** - Turn outlet on/off

## Device Requirements

- Netio device with JSON API support
- Network connectivity to Home Assistant
- Optional: Username/password if authentication is enabled

## Troubleshooting

### Connection Issues
- Verify IP address and port are correct
- Check network connectivity between HA and device
- Ensure device JSON API is enabled
- Try HTTP instead of HTTPS if connection fails

### Authentication Issues  
- Verify username and password are correct
- Some devices work without authentication (leave blank)
- Check device web interface for authentication settings

### Data Issues
- Verify device firmware is up to date
- Check device web interface shows data correctly
- Integration updates every 10 seconds by default

## Support

For issues and feature requests, please use the [GitHub issues page](https://github.com/avassdal/core/issues).

## Development

This integration follows Home Assistant development standards:
- Full type hints
- Comprehensive test coverage (77%)
- ConfigFlow for easy setup
- DataUpdateCoordinator for efficient polling
- Proper entity availability handling

## License

This project is licensed under the Apache License 2.0 - see the LICENSE file for details.
