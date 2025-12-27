from usb_disk import UsbDisk, get_usb_disks


def main() -> None:
    disks = get_usb_disks()
    if not disks:
        print("No USB disks found.")
        return

    for disk in disks:
        print(f"[{disk.device}] {disk.serial}")
        print(f"  {disk.product_name} ({disk.vendor})")
        print(f"  {disk.size_bytes / (1024**3):.1f} GB")
        if disk.mount_points:
            print(f"  Mounted: {', '.join(disk.mount_points)}")
        print()


if __name__ == "__main__":
    main()
