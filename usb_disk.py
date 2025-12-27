"""Cross-platform USB disk hardware serial and name retrieval.

Supports macOS, Linux, and Windows without external dependencies.
"""

from __future__ import annotations

import platform
import re
import subprocess
from pathlib import Path

from pydantic import BaseModel


class UsbDisk(BaseModel):
    """USB disk information."""

    model_config = {"frozen": True}

    device: str  # e.g., "disk6" (macOS), "sda" (Linux), "\\\\.\\PhysicalDrive1" (Windows)
    serial: str  # Hardware serial number
    product_name: str = ""  # USB product name
    vendor: str = ""  # Vendor name
    size_bytes: int = 0  # Disk size in bytes
    mount_points: tuple[str, ...] = ()  # Mounted volumes


def get_usb_disks() -> list[UsbDisk]:
    """Get all connected USB disks with their hardware serial numbers.

    Returns:
        List of UsbDisk objects containing device info.

    Raises:
        NotImplementedError: If the current platform is not supported.
    """
    system = platform.system()
    if system == "Darwin":
        return _get_usb_disks_macos()
    elif system == "Linux":
        return _get_usb_disks_linux()
    elif system == "Windows":
        return _get_usb_disks_windows()
    else:
        raise NotImplementedError(f"Unsupported platform: {system}")


def _get_usb_disks_macos() -> list[UsbDisk]:
    """Get USB disks on macOS using ioreg."""
    disks: list[UsbDisk] = []

    # Get USB mass storage devices with full hierarchy
    result = subprocess.run(
        ["ioreg", "-r", "-c", "IOUSBMassStorageInterfaceNub", "-l"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode != 0:
        return disks

    output = result.stdout

    # Parse each USB mass storage device block
    # Split by top-level device entries
    device_blocks = re.split(r"\+-o IOUSBMassStorageInterfaceNub", output)

    for block in device_blocks[1:]:  # Skip first empty split
        serial = ""
        product_name = ""
        vendor = ""
        bsd_name = ""
        size_bytes = 0

        # Extract USB serial
        serial_match = re.search(r'"kUSBSerialNumberString"\s*=\s*"([^"]+)"', block)
        if serial_match:
            serial = serial_match.group(1)

        # Extract product name
        product_match = re.search(r'"USB Product Name"\s*=\s*"([^"]+)"', block)
        if product_match:
            product_name = product_match.group(1)

        # Extract vendor (from SCSI info)
        vendor_match = re.search(r'"Vendor Identification"\s*=\s*"([^"]+)"', block)
        if vendor_match:
            vendor = vendor_match.group(1).strip()

        # Extract BSD name (whole disk)
        # Look for the first BSD Name that corresponds to a "Whole" = Yes disk
        bsd_matches = re.findall(r'"BSD Name"\s*=\s*"([^"]+)"', block)
        for bsd in bsd_matches:
            # Take the first one without 's' suffix (partition indicator)
            if not re.search(r"s\d+$", bsd):
                bsd_name = bsd
                break

        # Extract size
        size_match = re.search(r'"Size"\s*=\s*(\d+)', block)
        if size_match:
            size_bytes = int(size_match.group(1))

        if serial and bsd_name:
            # Get mount points for this disk
            mount_points = _get_mount_points_macos(bsd_name)
            disks.append(
                UsbDisk(
                    device=bsd_name,
                    serial=serial,
                    product_name=product_name,
                    vendor=vendor,
                    size_bytes=size_bytes,
                    mount_points=mount_points,
                )
            )

    return disks


def _get_mount_points_macos(bsd_name: str) -> tuple[str, ...]:
    """Get mount points for a disk on macOS."""
    mount_points: list[str] = []
    result = subprocess.run(
        ["diskutil", "list", "-plist", bsd_name],
        capture_output=True,
        text=True,
        timeout=5,
    )
    if result.returncode != 0:
        return tuple(mount_points)

    # Parse plist to find mount points
    import plistlib

    try:
        plist = plistlib.loads(result.stdout.encode())
        for part in plist.get("AllDisksAndPartitions", []):
            for partition in part.get("Partitions", []):
                mp = partition.get("MountPoint")
                if mp:
                    mount_points.append(mp)
    except Exception:
        pass

    return tuple(mount_points)


def _get_usb_disks_linux() -> list[UsbDisk]:
    """Get USB disks on Linux using sysfs."""
    disks: list[UsbDisk] = []
    block_path = Path("/sys/block")

    if not block_path.exists():
        return disks

    for device_path in block_path.iterdir():
        device_name = device_path.name

        # Skip non-physical devices
        if device_name.startswith(("loop", "ram", "dm-", "sr", "zram")):
            continue

        # Check if it's a USB device
        device_link = device_path / "device"
        if not device_link.exists():
            continue

        # Resolve the device path to check for USB
        try:
            real_path = device_link.resolve()
            real_path_str = str(real_path)
        except OSError:
            continue

        if "/usb" not in real_path_str:
            continue

        # Get serial number
        serial = ""
        serial_path = device_path / "device" / "serial"
        if serial_path.exists():
            serial = serial_path.read_text().strip()

        # Try alternative paths for serial
        if not serial:
            # Walk up to find USB device serial
            for parent in real_path.parents:
                usb_serial = parent / "serial"
                if usb_serial.exists():
                    serial = usb_serial.read_text().strip()
                    break

        # Get model/product name
        product_name = ""
        model_path = device_path / "device" / "model"
        if model_path.exists():
            product_name = model_path.read_text().strip()

        # Get vendor
        vendor = ""
        vendor_path = device_path / "device" / "vendor"
        if vendor_path.exists():
            vendor = vendor_path.read_text().strip()

        # Get size
        size_bytes = 0
        size_path = device_path / "size"
        if size_path.exists():
            try:
                # Size is in 512-byte sectors
                sectors = int(size_path.read_text().strip())
                size_bytes = sectors * 512
            except ValueError:
                pass

        # Get mount points
        mount_points = _get_mount_points_linux(device_name)

        if serial:  # Only include if we have a serial
            disks.append(
                UsbDisk(
                    device=device_name,
                    serial=serial,
                    product_name=product_name,
                    vendor=vendor,
                    size_bytes=size_bytes,
                    mount_points=mount_points,
                )
            )

    return disks


def _get_mount_points_linux(device_name: str) -> tuple[str, ...]:
    """Get mount points for a device on Linux."""
    mount_points: list[str] = []
    try:
        with open("/proc/mounts", "r") as f:
            for line in f:
                parts = line.split()
                if len(parts) >= 2:
                    dev, mount = parts[0], parts[1]
                    if device_name in dev:
                        # Unescape octal sequences in mount path
                        mount = mount.encode().decode("unicode_escape")
                        mount_points.append(mount)
    except OSError:
        pass
    return tuple(mount_points)


def _get_usb_disks_windows() -> list[UsbDisk]:
    """Get USB disks on Windows using PowerShell."""
    disks: list[UsbDisk] = []

    # Use PowerShell to get USB disk info (faster than wmic, more reliable)
    ps_script = """
Get-CimInstance -ClassName Win32_DiskDrive | Where-Object { $_.InterfaceType -eq 'USB' } | ForEach-Object {
    $disk = $_
    $partitions = Get-CimAssociatedInstance -InputObject $disk -ResultClassName Win32_DiskPartition
    $mountPoints = @()
    foreach ($partition in $partitions) {
        $logicalDisks = Get-CimAssociatedInstance -InputObject $partition -ResultClassName Win32_LogicalDisk
        foreach ($ld in $logicalDisks) {
            $mountPoints += $ld.DeviceID
        }
    }
    [PSCustomObject]@{
        DeviceID = $disk.DeviceID
        SerialNumber = $disk.SerialNumber
        Model = $disk.Model
        Size = $disk.Size
        MountPoints = ($mountPoints -join ",")
    }
} | ConvertTo-Csv -NoTypeInformation
"""

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
    except (FileNotFoundError, OSError):
        # Fall back to wmic if PowerShell fails
        return _get_usb_disks_windows_wmic()

    if result.returncode != 0:
        return _get_usb_disks_windows_wmic()

    lines = result.stdout.strip().split("\n")
    if len(lines) < 2:
        return disks

    # Parse CSV output (skip header)
    for line in lines[1:]:
        # Handle CSV parsing manually to avoid csv module overhead
        # Format: "DeviceID","SerialNumber","Model","Size","MountPoints"
        parts = re.findall(r'"([^"]*)"', line)
        if len(parts) >= 5:
            device_id, serial, model, size_str, mount_str = parts[:5]
            serial = serial.strip()
            if serial:
                try:
                    size_bytes = int(size_str) if size_str else 0
                except ValueError:
                    size_bytes = 0

                mount_points = tuple(m.strip() for m in mount_str.split(",") if m.strip())

                # Extract vendor from model (usually "Vendor Model")
                vendor = ""
                if " " in model:
                    vendor = model.split()[0]

                disks.append(
                    UsbDisk(
                        device=device_id,
                        serial=serial,
                        product_name=model,
                        vendor=vendor,
                        size_bytes=size_bytes,
                        mount_points=mount_points,
                    )
                )

    return disks


def _get_usb_disks_windows_wmic() -> list[UsbDisk]:
    """Fallback: Get USB disks on Windows using wmic."""
    disks: list[UsbDisk] = []

    try:
        result = subprocess.run(
            ["wmic", "diskdrive", "where", "InterfaceType='USB'", "get",
             "DeviceID,SerialNumber,Model,Size", "/format:csv"],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
    except (FileNotFoundError, OSError):
        return disks

    if result.returncode != 0:
        return disks

    lines = [l.strip() for l in result.stdout.strip().split("\n") if l.strip()]
    if len(lines) < 2:
        return disks

    # Skip header, parse CSV (Node,DeviceID,Model,SerialNumber,Size)
    for line in lines[1:]:
        parts = line.split(",")
        if len(parts) >= 5:
            _, device_id, model, serial, size_str = parts[:5]
            serial = serial.strip()
            if serial:
                try:
                    size_bytes = int(size_str) if size_str else 0
                except ValueError:
                    size_bytes = 0

                vendor = model.split()[0] if " " in model else ""

                # Get mount points separately
                mount_points = _get_mount_points_windows(device_id)

                disks.append(
                    UsbDisk(
                        device=device_id,
                        serial=serial,
                        product_name=model,
                        vendor=vendor,
                        size_bytes=size_bytes,
                        mount_points=mount_points,
                    )
                )

    return disks


def _get_mount_points_windows(device_id: str) -> tuple[str, ...]:
    """Get mount points for a device on Windows."""
    mount_points: list[str] = []

    # Extract disk number from device ID (e.g., \\.\\PHYSICALDRIVE1 -> 1)
    match = re.search(r"(\d+)$", device_id)
    if not match:
        return tuple(mount_points)

    disk_num = match.group(1)

    try:
        # Use PowerShell to get logical disks for this physical disk
        ps_cmd = f"""
Get-Partition -DiskNumber {disk_num} -ErrorAction SilentlyContinue |
Get-Volume -ErrorAction SilentlyContinue |
Select-Object -ExpandProperty DriveLetter
"""
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
        )
        if result.returncode == 0:
            for letter in result.stdout.strip().split("\n"):
                letter = letter.strip()
                if letter:
                    mount_points.append(f"{letter}:")
    except (FileNotFoundError, OSError):
        pass

    return tuple(mount_points)


if __name__ == "__main__":
    for disk in get_usb_disks():
        print(f"Device: {disk.device}")
        print(f"  Serial: {disk.serial}")
        print(f"  Product: {disk.product_name}")
        print(f"  Vendor: {disk.vendor}")
        print(f"  Size: {disk.size_bytes / (1024**3):.2f} GB")
        print(f"  Mounts: {', '.join(disk.mount_points) or 'None'}")
        print()
