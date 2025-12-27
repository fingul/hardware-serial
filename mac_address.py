"""Cross-platform MAC address retrieval.

Supports macOS, Linux, and Windows without external dependencies.
"""

from __future__ import annotations

import platform
import re
import subprocess
from pathlib import Path

from pydantic import BaseModel


class NetworkInterface(BaseModel):
    """Network interface information."""

    model_config = {"frozen": True}

    name: str  # Interface name (e.g., "en0", "eth0", "Ethernet")
    mac_address: str  # MAC address (e.g., "aa:bb:cc:dd:ee:ff")
    type: str = ""  # Interface type (e.g., "Ethernet", "Wi-Fi")


def get_mac_addresses() -> list[NetworkInterface]:
    """Get all network interfaces with their MAC addresses.

    Returns:
        List of NetworkInterface objects.

    Raises:
        NotImplementedError: If the current platform is not supported.
    """
    system = platform.system()
    if system == "Darwin":
        return _get_macs_macos()
    elif system == "Linux":
        return _get_macs_linux()
    elif system == "Windows":
        return _get_macs_windows()
    else:
        raise NotImplementedError(f"Unsupported platform: {system}")


def _get_macs_macos() -> list[NetworkInterface]:
    """Get MAC addresses on macOS using networksetup."""
    interfaces: list[NetworkInterface] = []

    result = subprocess.run(
        ["networksetup", "-listallhardwareports"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode != 0:
        return interfaces

    # Parse output format:
    # Hardware Port: Wi-Fi
    # Device: en0
    # Ethernet Address: aa:bb:cc:dd:ee:ff
    current_type = ""
    current_name = ""

    for line in result.stdout.splitlines():
        line = line.strip()
        if line.startswith("Hardware Port:"):
            current_type = line.split(":", 1)[1].strip()
        elif line.startswith("Device:"):
            current_name = line.split(":", 1)[1].strip()
        elif line.startswith("Ethernet Address:"):
            mac = line.split(":", 1)[1].strip()
            if mac and mac.lower() != "n/a" and current_name:
                interfaces.append(
                    NetworkInterface(
                        name=current_name,
                        mac_address=mac.lower(),
                        type=current_type,
                    )
                )
            current_type = ""
            current_name = ""

    return interfaces


def _get_macs_linux() -> list[NetworkInterface]:
    """Get MAC addresses on Linux using sysfs."""
    interfaces: list[NetworkInterface] = []
    net_path = Path("/sys/class/net")

    if not net_path.exists():
        return interfaces

    for iface in net_path.iterdir():
        name = iface.name

        # Skip loopback
        if name == "lo":
            continue

        addr_file = iface / "address"
        if not addr_file.exists():
            continue

        try:
            mac = addr_file.read_text().strip().lower()
        except OSError:
            continue

        # Skip empty or zero MAC addresses
        if not mac or mac == "00:00:00:00:00:00":
            continue

        # Determine interface type
        iface_type = ""
        type_file = iface / "type"
        if type_file.exists():
            try:
                type_code = int(type_file.read_text().strip())
                if type_code == 1:
                    iface_type = "Ethernet"
                elif type_code == 801:
                    iface_type = "Wi-Fi"
            except (ValueError, OSError):
                pass

        # Check if wireless
        if (iface / "wireless").exists() or (iface / "phy80211").exists():
            iface_type = "Wi-Fi"

        interfaces.append(
            NetworkInterface(
                name=name,
                mac_address=mac,
                type=iface_type,
            )
        )

    return interfaces


def _get_macs_windows() -> list[NetworkInterface]:
    """Get MAC addresses on Windows using PowerShell."""
    interfaces: list[NetworkInterface] = []

    ps_script = """
Get-NetAdapter | Where-Object { $_.MacAddress } | ForEach-Object {
    [PSCustomObject]@{
        Name = $_.Name
        MacAddress = $_.MacAddress
        InterfaceType = $_.InterfaceDescription
    }
} | ConvertTo-Csv -NoTypeInformation
"""

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=subprocess.CREATE_NO_WINDOW
            if hasattr(subprocess, "CREATE_NO_WINDOW")
            else 0,
        )
    except (FileNotFoundError, OSError):
        return _get_macs_windows_getmac()

    if result.returncode != 0:
        return _get_macs_windows_getmac()

    lines = result.stdout.strip().split("\n")
    if len(lines) < 2:
        return interfaces

    # Parse CSV output (skip header)
    for line in lines[1:]:
        parts = re.findall(r'"([^"]*)"', line)
        if len(parts) >= 3:
            name, mac, iface_type = parts[:3]
            if mac:
                # Convert Windows format (AA-BB-CC-DD-EE-FF) to standard
                mac = mac.replace("-", ":").lower()
                interfaces.append(
                    NetworkInterface(
                        name=name,
                        mac_address=mac,
                        type=iface_type,
                    )
                )

    return interfaces


def _get_macs_windows_getmac() -> list[NetworkInterface]:
    """Fallback: Get MAC addresses on Windows using getmac."""
    interfaces: list[NetworkInterface] = []

    try:
        result = subprocess.run(
            ["getmac", "/v", "/fo", "csv"],
            capture_output=True,
            text=True,
            timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW
            if hasattr(subprocess, "CREATE_NO_WINDOW")
            else 0,
        )
    except (FileNotFoundError, OSError):
        return interfaces

    if result.returncode != 0:
        return interfaces

    lines = result.stdout.strip().split("\n")
    if len(lines) < 2:
        return interfaces

    # Parse CSV: "Connection Name","Network Adapter","Physical Address","Transport Name"
    for line in lines[1:]:
        parts = re.findall(r'"([^"]*)"', line)
        if len(parts) >= 3:
            name, iface_type, mac = parts[:3]
            if mac and mac.lower() != "n/a":
                mac = mac.replace("-", ":").lower()
                interfaces.append(
                    NetworkInterface(
                        name=name,
                        mac_address=mac,
                        type=iface_type,
                    )
                )

    return interfaces


if __name__ == "__main__":
    for iface in get_mac_addresses():
        print(f"{iface.name}: {iface.mac_address} ({iface.type or 'Unknown'})")
