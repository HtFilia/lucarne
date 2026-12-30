"""The user's choices, kept in one JSON file on this computer."""

import json
import logging
import os
import sys
import threading
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


def _folder(linux_variable: str, linux_default: str, windows_name: str) -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        return base / "lucarne" / windows_name
    base = Path(os.environ.get(linux_variable) or Path.home() / linux_default)
    return base / "lucarne"


def config_folder() -> Path:
    return _folder("XDG_CONFIG_HOME", ".config", "config")


def data_folder() -> Path:
    return _folder("XDG_DATA_HOME", ".local/share", "data")


@dataclass(frozen=True)
class Place:
    name: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Settings:
    mac: str = ""  # empty: find the paired MiniToo
    scene: str = "dusk-ridge"
    hidden: list[str] = field(default_factory=list)  # scenes the joystick skips
    brightness: int = 80
    show_clock: bool = True
    show_claude: bool = True
    place: Place | None = None  # None: the weather stays clear
    rotate_minutes: int = 0  # 0: stay on the same scene
    lock_minutes: int = 7  # how long the screen stays on once the PC is locked
    off_from: str = ""  # "23:30": screen off from then…
    off_until: str = ""  # …until then. Empty: never
    power_off_at_shutdown: bool = True  # False: only its screen goes dark

    @classmethod
    def from_dict(cls, values: dict[str, Any]) -> Settings:
        """Ignores unknown names, so that an older version can read a newer file."""
        known = {item.name for item in fields(cls)}
        chosen = {name: value for name, value in values.items() if name in known}
        if isinstance(chosen.get("place"), dict):
            chosen["place"] = Place(**chosen["place"])
        settings = cls(**chosen)
        settings.check()
        return settings

    def check(self) -> None:
        """Raise ValueError if a value makes no sense."""
        numbers = {
            "brightness": (self.brightness, 1, 100),
            "rotate_minutes": (self.rotate_minutes, 0, 24 * 60),
            "lock_minutes": (self.lock_minutes, 0, 24 * 60),
        }
        for name, (value, low, high) in numbers.items():
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"{name} must be a whole number from {low} to {high}")
        for name in ("show_clock", "show_claude", "power_off_at_shutdown"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} must be true or false")
        for name in ("off_from", "off_until"):
            if getattr(self, name):
                minutes(getattr(self, name))
        if not isinstance(self.hidden, list):
            raise ValueError("hidden must be a list of scenes")


def minutes(clock: str) -> int:
    """'23:30' as minutes since midnight."""
    hours, _, rest = clock.partition(":")
    if not (hours.isdigit() and rest.isdigit() and int(hours) < 24 and int(rest) < 60):
        raise ValueError(f"{clock!r} isn't a time like 23:30")
    return int(hours) * 60 + int(rest)


class SettingsFile:
    """Thread-safe: the web page writes, the player reads."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or config_folder() / "settings.json"
        self._lock = threading.Lock()
        self._current = Settings()
        try:
            self._current = Settings.from_dict(json.loads(self.path.read_text("utf-8")))
        except FileNotFoundError:
            pass
        except (ValueError, TypeError) as error:
            log.warning("%s ignored: %s", self.path, error)

    @property
    def current(self) -> Settings:
        return self._current

    def update(self, **changes: Any) -> Settings:
        with self._lock:
            if isinstance(changes.get("place"), dict):
                changes["place"] = Place(**changes["place"])
            updated = replace(self._current, **changes)
            updated.check()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fresh = self.path.with_suffix(".new")
            fresh.write_text(json.dumps(asdict(updated), indent=2, ensure_ascii=False), "utf-8")
            fresh.replace(self.path)
            self._current = updated
            return updated
