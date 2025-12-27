# hardware-serial

Cross-platform Python library for retrieving hardware identifiers (USB disk serials, MAC addresses).

Supports macOS, Linux, and Windows without external dependencies.

## Installation

```bash
uv add hardware-serial
```

## Usage

### USB Disks

```python
from usb_disk import get_usb_disks

for disk in get_usb_disks():
    print(f"{disk.device}: {disk.serial}")
    print(f"  {disk.product_name} ({disk.vendor})")
    print(f"  {disk.size_bytes / (1024**3):.1f} GB")
    print(f"  Mounts: {', '.join(disk.mount_points)}")
```

### MAC Addresses

```python
from mac_address import get_mac_addresses

for iface in get_mac_addresses():
    print(f"{iface.name}: {iface.mac_address} ({iface.type})")
```

## CLI

```bash
python usb_disk.py
python mac_address.py
```

## Platform Implementation

| Platform | USB Disks | MAC Addresses |
|----------|-----------|---------------|
| macOS | `ioreg` + `diskutil` | `networksetup` |
| Linux | `/sys/block` | `/sys/class/net` |
| Windows | PowerShell (`Get-CimInstance`) | PowerShell (`Get-NetAdapter`) |
