# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

hardware-serial is a cross-platform Python library for retrieving hardware identifiers (USB disk serials, MAC addresses). Supports macOS, Linux, and Windows without external dependencies (uses only system tools).

## Commands

```bash
# Install dependencies (uses uv)
uv sync

# Run the CLI
uv run python main.py

# Run directly
python main.py
python usb_disk.py
```

## Architecture

The codebase consists of two files:

- `usb_disk.py`: Core module with `UsbDisk` dataclass and platform-specific detection functions
- `main.py`: Simple CLI entry point

### Platform Detection Strategy

`get_usb_disks()` dispatches to platform-specific implementations:

- **macOS**: Uses `ioreg` to query IOUSBMassStorageInterfaceNub devices and `diskutil` for mount points
- **Linux**: Reads `/sys/block` sysfs entries, checking for `/usb` in device paths
- **Windows**: Uses PowerShell with CIM instances (Win32_DiskDrive), falls back to `wmic`

### Key Data Structure

```python
@dataclass(frozen=True, slots=True)
class UsbDisk:
    device: str           # "disk6" (macOS), "sda" (Linux), "\\\\.\\PhysicalDrive1" (Windows)
    serial: str           # Hardware serial number
    product_name: str     # USB product name
    vendor: str           # Vendor name
    size_bytes: int       # Disk size
    mount_points: tuple[str, ...]  # Mounted volumes
```
