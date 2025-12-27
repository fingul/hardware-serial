# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

hardware-serial is a cross-platform Python library for retrieving hardware identifiers (USB disk serials, MAC addresses). Supports macOS, Linux, and Windows without external dependencies (uses only system tools).

## Commands

```bash
# Install dependencies (uses uv)
uv sync --dev

# Run tests
uv run pytest -v

# Run single test
uv run pytest test_hardware.py::TestUsbDisk::test_usb_disk_model -v

# Run the CLI
uv run python usb_disk.py
uv run python mac_address.py
```

## Architecture

- `usb_disk.py`: `UsbDisk` Pydantic model and `get_usb_disks()` with platform-specific detection
- `mac_address.py`: `NetworkInterface` Pydantic model and `get_mac_addresses()` with platform-specific detection
- `test_hardware.py`: pytest tests for both modules

### Platform Detection Strategy

`get_usb_disks()` dispatches to platform-specific implementations:

- **macOS**: Uses `ioreg` to query IOUSBMassStorageInterfaceNub devices and `diskutil` for mount points
- **Linux**: Reads `/sys/block` sysfs entries, checking for `/usb` in device paths
- **Windows**: Uses PowerShell with CIM instances (Win32_DiskDrive), falls back to `wmic`

### Pydantic Models

```python
class UsbDisk(BaseModel):
    device: str           # "disk6" (macOS), "sda" (Linux), "\\\\.\\PhysicalDrive1" (Windows)
    serial: str           # Hardware serial number
    product_name: str     # USB product name
    vendor: str           # Vendor name
    size_bytes: int       # Disk size
    mount_points: tuple[str, ...]  # Mounted volumes

class NetworkInterface(BaseModel):
    name: str             # "en0", "eth0", "Ethernet"
    mac_address: str      # "aa:bb:cc:dd:ee:ff"
    type: str             # "Ethernet", "Wi-Fi"
```
