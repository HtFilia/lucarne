"""Lock, sleep and shutdown of the computer, passed on to the player."""

import sys
import threading
from collections.abc import Callable

from ..player import Goodbye, Player


def goodbye_for(power_off_at_shutdown: bool, reboot: bool) -> Goodbye:
    """A restart brings the app back within a minute, so the MiniToo stays on:
    once powered off, only its own button starts it."""
    return Goodbye.POWER_OFF if power_off_at_shutdown and not reboot else Goodbye.SCREEN_OFF


def watch(player: Player, power_off_at_shutdown: Callable[[], bool]) -> threading.Thread:
    if sys.platform == "win32":
        from .windows import WindowsDesk as Desk
    else:
        from .linux import LinuxDesk as Desk
    desk = Desk(player, power_off_at_shutdown)
    desk.start()
    return desk
