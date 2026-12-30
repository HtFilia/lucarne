"""Starts the app at login: a systemd user service, or Windows' Run key."""

import subprocess
import sys
from pathlib import Path

if sys.platform == "win32":
    import winreg

    RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

    def _windowless_python() -> Path:
        return Path(sys.executable).with_name("pythonw.exe")

    def turn_on() -> str:
        command = f'"{_windowless_python()}" -m lucarne run --log-file'
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.SetValueEx(key, "Lucarne", 0, winreg.REG_SZ, command)
        subprocess.Popen([_windowless_python(), "-m", "lucarne", "run", "--log-file"])
        return "Lucarne is running, and starts at every login"

    def turn_off() -> str:
        try:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.DeleteValue(key, "Lucarne")
        except FileNotFoundError:
            pass
        return "Lucarne no longer starts at login; it runs until you log out"

else:
    UNIT = Path.home() / ".config/systemd/user/lucarne.service"

    def _systemctl(*words: str) -> None:
        subprocess.run(["systemctl", "--user", *words], check=True)

    def turn_on() -> str:
        UNIT.parent.mkdir(parents=True, exist_ok=True)
        UNIT.write_text(
            f"""[Unit]
Description=Lucarne, pixel-art scenes on the MiniToo

[Service]
ExecStart={sys.executable} -m lucarne run
Restart=on-failure
RestartSec=5
TimeoutStopSec=8

[Install]
WantedBy=default.target
""",
            "utf-8",
        )
        _systemctl("daemon-reload")
        _systemctl("enable", "lucarne.service")
        _systemctl("restart", "lucarne.service")
        return "Lucarne is running, and starts at every login"

    def turn_off() -> str:
        if UNIT.exists():
            _systemctl("disable", "--now", "lucarne.service")
            UNIT.unlink()
            _systemctl("daemon-reload")
        return "Lucarne is stopped and no longer starts at login"
