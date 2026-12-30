"""Finds the MiniToo among the devices this computer already knows."""

import shutil
import subprocess
import sys

NAME = "Divoom MiniToo"

if sys.platform == "win32":
    import winreg

    DEVICES = r"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices"

    def find_minitoo() -> str | None:
        """Its Bluetooth address, or None if it was never paired here."""
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, DEVICES) as root:
                for index in range(winreg.QueryInfoKey(root)[0]):
                    address = winreg.EnumKey(root, index)
                    if _name(root, address).startswith(NAME):
                        return ":".join(address[at : at + 2] for at in range(0, 12, 2)).upper()
        except FileNotFoundError:
            pass
        return None

    def _name(root: winreg.HKEYType, address: str) -> str:
        with winreg.OpenKey(root, address) as device:
            try:
                return bytes(winreg.QueryValueEx(device, "Name")[0]).decode("utf-8", "replace")
            except FileNotFoundError:
                return ""

else:

    def find_minitoo() -> str | None:
        """Its Bluetooth address, or None if it was never paired here."""
        if not shutil.which("bluetoothctl"):
            return None
        try:
            listing = subprocess.run(
                ["bluetoothctl", "devices"], capture_output=True, text=True, timeout=5
            ).stdout
        except subprocess.TimeoutExpired:
            return None
        for line in listing.splitlines():
            # "Device AA:BB:CC:DD:EE:FF Divoom MiniToo-Audio"
            parts = line.split(maxsplit=2)
            if len(parts) == 3 and parts[2].startswith(NAME):
                return parts[1]
        return None
