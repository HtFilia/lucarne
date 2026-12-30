"""Decides what the MiniToo shows, and keeps showing it.

One thread owns the Bluetooth link. The other threads (web page, weather, desk
events) only leave wishes here; the player picks them up within a third of a
second.
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from . import protocol
from .art.canvas import canvas
from .art.overlay import Claude, compose
from .art.scene import Loop
from .art.sky import Weather
from .find import find_minitoo
from .gallery import Gallery
from .link import Link, LinkError
from .settings import Settings, SettingsFile, minutes

log = logging.getLogger(__name__)

# Faces the MiniToo doesn't have: landing on one with the joystick makes it ask
# for it, which tells us the direction. Seven, so that up to three pushes missed
# in a row are still counted the right way round.
JOYSTICK_FACES = [9101 + number for number in range(7)]
RETRY_SECONDS = (2, 4, 8, 15, 30)
POLL_SECONDS = 0.3
CLAUDE_LASTS = {
    Claude.WAITING: 2 * 3600.0,
    Claude.WORKING: 45 * 60.0,
    Claude.DONE: 5 * 60.0,
    Claude.IDLE: 0.0,
}


class Goodbye(Enum):
    SCREEN_OFF = "screen off"
    POWER_OFF = "power off"


@dataclass(frozen=True)
class Shown:
    """Everything the picture depends on: a new one is sent when this changes."""

    scene: str
    weather: Weather
    clock: str
    claude: Claude


@dataclass(frozen=True)
class Status:
    connected: bool
    problem: str
    scene: str
    weather: Weather
    claude: Claude
    screen_on: bool


def joystick_steps(before: int | None, face: int) -> int:
    """How many scenes to move, from the faces the joystick went through."""
    if before is None:
        return 1
    count = len(JOYSTICK_FACES)
    steps = (face - before) % count
    return steps - count if steps > count // 2 else steps


def in_off_hours(settings: Settings, now: datetime) -> bool:
    if not (settings.off_from and settings.off_until):
        return False
    start, end = minutes(settings.off_from), minutes(settings.off_until)
    current = now.hour * 60 + now.minute
    return start <= current < end if start <= end else current >= start or current < end


class Player(threading.Thread):
    def __init__(
        self,
        settings: SettingsFile,
        gallery: Gallery,
        open_link: Callable[[str], Link] = Link.open,
        find: Callable[[], str | None] = find_minitoo,
    ) -> None:
        super().__init__(name="player", daemon=True)
        self._settings = settings
        self._gallery = gallery
        self._open_link = open_link
        self._find = find
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._weather: Weather | None = None
        self._tried_weather: Weather | None = None
        self._claude: dict[str, tuple[Claude, float]] = {}
        self._locked_at: float | None = None
        self._goodbye: Goodbye | None = None
        self._gone = threading.Event()
        self._asleep = False
        self._joystick: int | None = None
        self._rotated_at = time.monotonic()
        self._connected = False
        self._problem = ""
        self._screen_on = False

    # --- Wishes, from any thread ------------------------------------------

    def show(self, key: str) -> None:
        if key not in self._gallery:
            raise KeyError(key)
        self._rotated_at = time.monotonic()
        self._settings.update(scene=key)

    def step(self, count: int = 1) -> str:
        """Move along the scenes that aren't hidden; returns the new one."""
        settings = self._settings.current
        keys = [s.key for s in self._gallery.scenes if s.key not in settings.hidden]
        if not keys:
            return settings.scene
        if settings.scene in keys:
            place = keys.index(settings.scene) + count
        else:
            place = 0 if count > 0 else -1
        self.show(keys[place % len(keys)])
        return keys[place % len(keys)]

    def set_weather(self, weather: Weather | None) -> None:
        """None: unknown, so that every scene has its own weather."""
        self._weather = weather

    def try_weather(self, weather: Weather | None) -> None:
        """Pretend, to see the scenes in it. None: back to the real weather."""
        self._tried_weather = weather

    def set_claude(self, session: str, state: Claude) -> None:
        with self._lock:
            self._claude[session] = (state, time.monotonic())

    def set_locked(self, locked: bool) -> None:
        self._locked_at = time.monotonic() if locked else None
        log.info("PC %s", "locked" if locked else "unlocked")

    def leave(self, goodbye: Goodbye, seconds: float = 4.0) -> None:
        """Send the last command and let go of the MiniToo, before returning."""
        log.info("goodbye: %s", goodbye.value)
        self._gone.clear()
        self._goodbye = goodbye
        self._wake.set()
        if self._connected:
            self._gone.wait(seconds)

    def come_back(self) -> None:
        """After the PC slept, or if it didn't shut down after all."""
        self._goodbye = None
        self._wake.set()

    @property
    def is_gone(self) -> bool:
        """The goodbye was said and nothing called the player back."""
        return self._goodbye is not None

    @property
    def status(self) -> Status:
        return Status(
            connected=self._connected,
            problem=self._problem,
            scene=self._settings.current.scene,
            weather=self._weather_in(self._settings.current.scene),
            claude=self._effective_claude(),
            screen_on=self._screen_on,
        )

    # --- What to show -----------------------------------------------------

    def _weather_in(self, key: str) -> Weather:
        """The weather that scene is drawn in, now."""
        if key not in self._gallery or not self._gallery[key].follows_weather:
            return Weather.CLEAR
        return self._tried_weather or self._weather or self._gallery[key].own_weather

    def _effective_claude(self) -> Claude:
        """The most urgent state among the sessions that gave news recently."""
        now = time.monotonic()
        with self._lock:
            for session, (state, since) in list(self._claude.items()):
                if now - since > CLAUDE_LASTS[state]:
                    del self._claude[session]
            states = {state for state, _ in self._claude.values()}
        return next((state for state in Claude if state in states), Claude.IDLE)

    def _wanted(self, now: datetime) -> Shown | None:
        """None: the screen should be dark."""
        settings = self._settings.current
        if in_off_hours(settings, now):
            return None
        if self._locked_at is not None:
            locked_for = time.monotonic() - self._locked_at
            if locked_for >= settings.lock_minutes * 60:
                return None
        scene = settings.scene
        if scene not in self._gallery:
            scene = self._gallery.scenes[0].key
        return Shown(
            scene=scene,
            weather=self._weather_in(scene),
            clock=f"{now:%H:%M}" if settings.show_clock else "",
            claude=self._effective_claude() if settings.show_claude else Claude.IDLE,
        )

    def _compose(self, wanted: Shown, now: datetime) -> Loop:
        loop = self._gallery.loop(wanted.scene, wanted.weather)
        scene = self._gallery[wanted.scene]
        return compose(scene, loop, now if wanted.clock else None, wanted.claude)

    def picture(self) -> Loop:
        """What the screen shows now, for the web page: black when it's off."""
        now = datetime.now()
        wanted = self._wanted(now)
        return self._compose(wanted, now) if wanted else Loop([canvas((0, 0, 0))], 1000)

    def _draw_ahead(self) -> None:
        """While idle, draw one scene the joystick may reach next."""
        hidden = self._settings.current.hidden
        for scene in self._gallery.scenes:
            weather = self._weather_in(scene.key)
            if scene.key not in hidden and not self._gallery.is_drawn(scene.key, weather):
                self._gallery.loop(scene.key, weather)
                return

    def _rotate(self) -> None:
        every = self._settings.current.rotate_minutes * 60
        if every and time.monotonic() - self._rotated_at >= every:
            self.step()

    # --- The thread -------------------------------------------------------

    def run(self) -> None:
        failures = 0
        while True:
            if self._goodbye is not None:
                self._gone.set()
                self._wake.wait()
                self._wake.clear()
                continue
            try:
                self._serve()
                failures = 0
            except LinkError as error:
                failures = 1 if self._connected else failures + 1
                if str(error) != self._problem:
                    log.warning("%s", error)
                self._problem = str(error)
            finally:
                self._connected = False
                self._screen_on = False
            if self._goodbye is None:
                self._wake.wait(RETRY_SECONDS[min(max(failures, 1), len(RETRY_SECONDS)) - 1])
                self._wake.clear()

    def _serve(self) -> None:
        """Stay connected until something breaks or it's time to go."""
        mac = self._settings.current.mac or self._find()
        if not mac:
            raise LinkError("no MiniToo is paired with this computer")
        link = self._open_link(mac)
        try:
            self._connected, self._problem = True, ""
            log.info("connected")
            link.set_joystick_faces(JOYSTICK_FACES)
            self._play(link)
            if self._goodbye is Goodbye.POWER_OFF:
                link.power_off()
            elif self._goodbye is Goodbye.SCREEN_OFF:
                link.screen(False)
            # Let the command leave before the socket closes.
            time.sleep(0.3)
        finally:
            link.close()

    def _play(self, link: Link) -> None:
        shown: Shown | None = None
        dark: bool | None = None
        brightness: int | None = None
        while self._goodbye is None:
            settings, now = self._settings.current, datetime.now()
            if settings.brightness != brightness:
                brightness = settings.brightness
                link.set_brightness(brightness)
            self._rotate()
            wanted = self._wanted(now)
            if wanted is None:
                if dark is not True:
                    link.screen(False)
                    dark, shown = True, None
            elif wanted != shown:
                started = time.monotonic()
                loop = self._compose(wanted, now)
                payload = protocol.encode_picture(loop.frames, loop.ms)
                if not link.show(payload, lambda: self._goodbye is None):
                    return
                log.info(
                    "%s, %s, %s: %.0f KB in %.1f s",
                    wanted.scene,
                    wanted.weather,
                    wanted.clock or "no clock",
                    len(payload) / 1000,
                    time.monotonic() - started,
                )
                shown = wanted
                if dark is not False:
                    link.screen(True)
                    dark = False
            else:
                self._draw_ahead()
            self._screen_on = not dark
            for reply in link.poll(POLL_SECONDS):
                face = link.wanted_face(reply)
                if face is None or face not in JOYSTICK_FACES:
                    continue
                # It asks up to three times; only the first one is a push. The
                # screen says "loading" until it gets a picture in any case.
                shown = None
                if face != self._joystick:
                    self.step(joystick_steps(self._joystick, face))
                    self._joystick = face
