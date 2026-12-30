"""Checks that the app works on this system, without a MiniToo.

    just smoke

Draws every scene in every weather, plays the app's thread against a pretend
MiniToo, then starts and stops the real app. On Windows it also checks what only
exists there: Bluetooth sockets, the messages about locking and shutting down,
and starting at login (only in CI, as it changes the user's registry).
"""

import json
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from lucarne import cli, protocol
from lucarne.art import SCENES
from lucarne.art.canvas import H, W
from lucarne.art.sky import Weather
from lucarne.gallery import Gallery
from lucarne.link import Link
from lucarne.player import JOYSTICK_FACES, Goodbye, Player
from lucarne.settings import SettingsFile

LARGEST = 200_000  # bytes; the MiniToo receives about 45 KB per second


def until(what: str, true: Callable[[], bool], seconds: float = 15) -> None:
    end = time.monotonic() + seconds
    while not true():
        if time.monotonic() > end:
            sys.exit(f"FAILED: {what}")
        time.sleep(0.02)
    print("ok:", what)


def draw(job: tuple[int, Weather]) -> tuple[str, int]:
    index, weather = job
    loop = SCENES[index].draw(weather)
    assert all(frame.shape == (H, W, 3) for frame in loop.frames)
    payload = protocol.encode_picture(loop.frames, loop.ms)
    return f"{SCENES[index].key} {weather}", len(payload)


def scenes() -> None:
    jobs = [
        (index, weather)
        for index, scene in enumerate(SCENES)
        for weather in (Weather if scene.follows_weather else [Weather.CLEAR])
    ]
    with ProcessPoolExecutor() as pool:
        sizes = dict(pool.map(draw, jobs))
    name = max(sizes, key=lambda key: sizes[key])
    assert sizes[name] < LARGEST, f"{name} is {sizes[name]} bytes"
    print(f"ok: {len(sizes)} drawings, the largest is {name}, {sizes[name] // 1000} KB")


class PretendMiniToo:
    """Answers like the real one, and notes what it was told."""

    def __init__(self) -> None:
        self.screen_on: bool | None = None
        self.pictures = 0
        self.powered_off = False
        self.closed = False
        self._answers: list[bytes] = []
        self._length = 0
        self._received = 0

    def settimeout(self, value: float | None, /) -> None:
        pass

    def close(self) -> None:
        self.closed = True

    def push_joystick(self, face: int) -> None:
        wanted = bytes([protocol.FACE_WANTED]) + face.to_bytes(4, "little")
        self._answer(protocol.EXTENDED, wanted)

    def _answer(self, opcode: int, data: bytes) -> None:
        body = bytes([4, opcode, 0x55]) + data
        head = (len(body) + 2).to_bytes(2, "little") + body
        self._answers.append(b"\x01" + head + (sum(head) & 0xFFFF).to_bytes(2, "little") + b"\x02")

    def sendall(self, data: bytes, /) -> None:
        opcode, body = data[3], data[4:-3]
        if opcode == protocol.LIVE_PICTURE and body[0] == 0:
            self._length, self._received = int.from_bytes(body[1:5], "little"), 0
            self._answer(opcode, b"\x00")
        elif opcode == protocol.LIVE_PICTURE:
            self._received += len(body) - 7
            if self._received == self._length:
                self.pictures += 1
                self._answer(protocol.EXTENDED, bytes([protocol.PICTURE_DONE, 1]))
        elif opcode == protocol.EXTENDED and body[0] == protocol.SCREEN:
            self.screen_on = bool(body[1])
        elif opcode == protocol.POWER_OFF:
            self.powered_off = True

    def recv(self, size: int, /) -> bytes:
        if not self._answers:
            time.sleep(0.02)
            raise TimeoutError
        return self._answers.pop(0)


def player(folder: Path) -> None:
    settings = SettingsFile(folder / "settings.json")
    settings.update(lock_minutes=0)
    device = PretendMiniToo()
    playing = Player(
        settings,
        Gallery(folder / "pictures"),
        open_link=lambda _: Link(device),
        find=lambda: "pretend",
    )
    playing.start()
    until("the first picture is shown", lambda: device.pictures == 1 and device.screen_on is True)
    device.push_joystick(JOYSTICK_FACES[1])
    until("the joystick changes the scene", lambda: settings.current.scene == SCENES[1].key)
    device.push_joystick(JOYSTICK_FACES[0])
    until("and goes back", lambda: settings.current.scene == SCENES[0].key)
    until("each time with a picture", lambda: device.pictures == 3)
    playing.set_locked(True)
    until("locked: the screen goes dark", lambda: device.screen_on is False)
    playing.set_locked(False)
    until("unlocked: it comes back", lambda: device.screen_on is True)
    playing.leave(Goodbye.SCREEN_OFF)
    until("sleep: dark and disconnected", lambda: not device.screen_on and device.closed)
    playing.come_back()
    until("awake: it comes back", lambda: device.screen_on is True)
    playing.leave(Goodbye.POWER_OFF)
    until("shutdown: the MiniToo powers off", lambda: device.powered_off)


def app(folder: Path) -> None:
    """The real program, with folders of its own."""
    # Its own names for the folders, on both systems.
    here = {"XDG_CONFIG_HOME": folder, "XDG_DATA_HOME": folder, "LOCALAPPDATA": folder}
    environment = os.environ | {name: str(path) for name, path in here.items()}
    running = subprocess.Popen([sys.executable, "-m", "lucarne", "run"], env=environment)
    try:
        until("the app answers", answers)
        cli.call("/api/show", {"scene": "hearth"})
        saved = next(folder.rglob("settings.json"))
        assert json.loads(saved.read_text("utf-8"))["scene"] == "hearth"
        cli.stop()
        assert running.wait(10) == 0
        print("ok: it stops when asked")
    finally:
        running.kill()


def answers() -> bool:
    try:
        return bool(cli.call("/api/state")["scenes"])
    except cli.NotRunning:
        return False


if sys.platform == "win32":

    def windows() -> None:
        import ctypes
        import socket

        from lucarne import autostart, desk
        from lucarne.desk import windows as messages
        from lucarne.find import find_minitoo

        assert hasattr(socket, "AF_BLUETOOTH"), "no Bluetooth sockets in this Python"
        print("ok: Bluetooth sockets; paired MiniToo:", find_minitoo())

        heard: list[object] = []

        class Listener:
            def set_locked(self, locked: bool) -> None:
                heard.append(locked)

            def leave(self, goodbye: Goodbye, seconds: float = 4.0) -> None:
                heard.append(goodbye)

            def come_back(self) -> None:
                heard.append("back")

        watcher = desk.watch(Listener(), lambda: True)  # pyrefly: ignore
        assert isinstance(watcher, messages.WindowsDesk) and watcher.ready.wait(10)
        send = ctypes.WinDLL("user32").SendMessageW
        send.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
        for message, wparam, lparam in (
            (messages.WM_WTSSESSION_CHANGE, messages.WTS_SESSION_LOCK, 1),
            (messages.WM_WTSSESSION_CHANGE, messages.WTS_SESSION_UNLOCK, 1),
            (messages.WM_POWERBROADCAST, messages.PBT_APMSUSPEND, 0),
            (messages.WM_POWERBROADCAST, messages.PBT_APMRESUMEAUTOMATIC, 0),
            (messages.WM_ENDSESSION, 1, messages.ENDSESSION_LOGOFF),
            (messages.WM_ENDSESSION, 1, 0),
        ):
            send(watcher.window, message, wparam, lparam)
        expected = [True, False, Goodbye.SCREEN_OFF, "back", Goodbye.SCREEN_OFF, Goodbye.POWER_OFF]
        assert heard == expected, heard
        print("ok: lock, sleep, log-out and shutdown messages arrive")

        if os.environ.get("CI"):
            print(autostart.turn_on())
            until("the windowless app answers", answers)
            print(autostart.turn_off())
            assert not answers()

else:

    def windows() -> None:
        pass


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        scenes()
        player(Path(name) / "player")
        if answers():
            print("skipped: Lucarne is running, so a second one can't start")
        else:
            app(Path(name) / "app")
        windows()
