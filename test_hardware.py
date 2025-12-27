"""Tests for hardware serial retrieval modules."""

import platform

import pytest

from mac_address import NetworkInterface, get_mac_addresses
from usb_disk import UsbDisk, get_usb_disks


class TestUsbDisk:
    """Tests for USB disk detection."""

    def test_usb_disk_model(self):
        """Test UsbDisk model creation."""
        disk = UsbDisk(
            device="disk1",
            serial="ABC123",
            product_name="Test Drive",
            vendor="TestVendor",
            size_bytes=1000000000,
            mount_points=("/mnt/test",),
        )
        assert disk.device == "disk1"
        assert disk.serial == "ABC123"
        assert disk.product_name == "Test Drive"
        assert disk.vendor == "TestVendor"
        assert disk.size_bytes == 1000000000
        assert disk.mount_points == ("/mnt/test",)

    def test_usb_disk_model_defaults(self):
        """Test UsbDisk model with default values."""
        disk = UsbDisk(device="sda", serial="XYZ789")
        assert disk.device == "sda"
        assert disk.serial == "XYZ789"
        assert disk.product_name == ""
        assert disk.vendor == ""
        assert disk.size_bytes == 0
        assert disk.mount_points == ()

    def test_usb_disk_frozen(self):
        """Test that UsbDisk is immutable."""
        disk = UsbDisk(device="disk1", serial="ABC123")
        with pytest.raises(Exception):
            disk.serial = "NEW"

    def test_get_usb_disks_returns_list(self):
        """Test that get_usb_disks returns a list."""
        result = get_usb_disks()
        assert isinstance(result, list)

    def test_get_usb_disks_items_are_usb_disk(self):
        """Test that get_usb_disks returns UsbDisk objects."""
        result = get_usb_disks()
        for disk in result:
            assert isinstance(disk, UsbDisk)
            assert disk.device
            assert disk.serial


class TestNetworkInterface:
    """Tests for MAC address detection."""

    def test_network_interface_model(self):
        """Test NetworkInterface model creation."""
        iface = NetworkInterface(
            name="eth0",
            mac_address="aa:bb:cc:dd:ee:ff",
            type="Ethernet",
        )
        assert iface.name == "eth0"
        assert iface.mac_address == "aa:bb:cc:dd:ee:ff"
        assert iface.type == "Ethernet"

    def test_network_interface_model_defaults(self):
        """Test NetworkInterface model with default values."""
        iface = NetworkInterface(name="en0", mac_address="11:22:33:44:55:66")
        assert iface.name == "en0"
        assert iface.mac_address == "11:22:33:44:55:66"
        assert iface.type == ""

    def test_network_interface_frozen(self):
        """Test that NetworkInterface is immutable."""
        iface = NetworkInterface(name="eth0", mac_address="aa:bb:cc:dd:ee:ff")
        with pytest.raises(Exception):
            iface.name = "eth1"

    def test_get_mac_addresses_returns_list(self):
        """Test that get_mac_addresses returns a list."""
        result = get_mac_addresses()
        assert isinstance(result, list)

    def test_get_mac_addresses_items_are_network_interface(self):
        """Test that get_mac_addresses returns NetworkInterface objects."""
        result = get_mac_addresses()
        for iface in result:
            assert isinstance(iface, NetworkInterface)
            assert iface.name
            assert iface.mac_address

    def test_get_mac_addresses_valid_mac_format(self):
        """Test that MAC addresses are in valid format."""
        import re

        mac_pattern = re.compile(r"^([0-9a-f]{2}:){5}[0-9a-f]{2}$")
        result = get_mac_addresses()
        for iface in result:
            assert mac_pattern.match(iface.mac_address), f"Invalid MAC: {iface.mac_address}"


class TestPlatformSupport:
    """Tests for platform support."""

    def test_current_platform_supported(self):
        """Test that current platform is supported."""
        system = platform.system()
        assert system in ("Darwin", "Linux", "Windows")

        # Should not raise
        get_usb_disks()
        get_mac_addresses()
