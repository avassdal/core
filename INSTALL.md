# Installation Guide - Netio Custom Integration

## Method 1: Manual Installation

### Step 1: Download Integration Files
1. Download the netio integration folder from this repository
2. Copy the entire `netio` folder to your Home Assistant `custom_components` directory

Your file structure should look like:
```
config/
├── custom_components/
│   └── netio/
│       ├── __init__.py
│       ├── manifest.json
│       ├── config_flow.py
│       ├── coordinator.py
│       ├── const.py
│       ├── sensor.py
│       ├── switch.py
│       └── quality_scale.yaml
```

### Step 2: Install Python Dependencies
The integration requires the PyNetio library. You have two options:

**Option A: Using pip (if you have access to HA Python environment):**
```bash
pip install git+https://github.com/avassdal/PyNetio.git@security/update-dependencies
```

**Option B: Let Home Assistant handle it automatically:**
Home Assistant will automatically install the required dependencies when you add the integration.

### Step 3: Restart Home Assistant
Restart Home Assistant to load the new integration.

### Step 4: Add Integration
1. Go to **Settings** → **Devices & Services**
2. Click **Add Integration**
3. Search for "Netio Power Strip"
4. Follow the configuration steps

## Method 2: HACS Installation

### Prerequisites
- [HACS](https://hacs.xyz/) must be installed

### Steps
1. In HACS, go to **Integrations**
2. Click the three dots in the top right corner
3. Select **Custom repositories**
4. Add repository: `https://github.com/avassdal/core`
5. Category: **Integration**
6. Click **ADD**
7. Search for "Netio" and install
8. Restart Home Assistant
9. Add the integration via **Settings** → **Devices & Services**

## Configuration

When adding the integration, you'll need:

- **Host**: IP address of your Netio device (e.g., `192.168.1.100`)
- **Username**: Login username (optional, leave blank if no auth)
- **Password**: Login password (optional, leave blank if no auth)
- **Port**: Device port (default: `80`)
- **Use HTTPS**: Enable if your device supports HTTPS

## Supported Devices

- Netio 4C
- Netio 4All  
- Netio 4
- Other Netio devices with JSON API support

## Troubleshooting

### Integration Not Found
- Ensure you copied files to the correct directory
- Restart Home Assistant after copying files
- Check Home Assistant logs for errors

### Connection Failed
- Verify device IP address and port
- Test device web interface in browser
- Check network connectivity
- Try without authentication first

### Dependencies Not Installing
- Ensure Home Assistant has internet access
- Check the logs for dependency installation errors
- Manually install PyNetio if needed

### Authentication Issues
- Some devices work without credentials (leave blank)
- Check device web interface for correct username/password
- Verify authentication is enabled on device

## Entities Created

### Per Outlet:
**Sensors:**
- `sensor.netio_outlet_X_current` - Current (A)
- `sensor.netio_outlet_X_voltage` - Voltage (V)  
- `sensor.netio_outlet_X_power` - Power (W)
- `sensor.netio_outlet_X_power_factor` - Power Factor (%)
- `sensor.netio_outlet_X_energy` - Energy (Wh)

**Switches:**
- `switch.netio_outlet_X` - Outlet control

Where `X` is the outlet number (1-4 for most devices).

## Support

For issues, please check:
1. Home Assistant logs: **Settings** → **System** → **Logs**
2. Device web interface functionality  
3. Network connectivity between HA and device
4. [GitHub Issues](https://github.com/avassdal/core/issues)
