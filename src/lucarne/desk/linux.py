"""systemd-logind tells when the session locks and when the PC goes down."""

import logging
import os
import threading
import time
from collections.abc import Callable
from typing import Any

from jeepney import DBusAddress, MatchRule, Message, Properties, message_bus, new_method_call
from jeepney.io.blocking import DBusConnection, open_dbus_connection

from ..player import Goodbye, Player
from . import goodbye_for

log = logging.getLogger(__name__)

BUS = "org.freedesktop.login1"
MANAGER = DBusAddress("/org/freedesktop/login1", BUS, f"{BUS}.Manager")


class LinuxDesk(threading.Thread):
    def __init__(self, player: Player, power_off_at_shutdown: Callable[[], bool]) -> None:
        super().__init__(name="desk", daemon=True)
        self._player = player
        self._power_off = power_off_at_shutdown
        self._inhibitor: int | None = None
        self._reboot = False

    def run(self) -> None:
        while True:
            try:
                self._watch()
            except Exception:  # losing the bus must not lose the pictures
                log.exception("no lock or shutdown events, trying again in a minute")
            time.sleep(60)

    def _watch(self) -> None:
        with open_dbus_connection("SYSTEM", enable_fds=True) as bus:
            session = self._session(bus)
            rules = [
                MatchRule(type="signal", interface=MANAGER.interface, path=MANAGER.object_path),
                MatchRule(
                    type="signal",
                    interface="org.freedesktop.DBus.Properties",
                    member="PropertiesChanged",
                    path=session,
                ),
            ]
            for rule in rules:
                bus.send_and_get_reply(message_bus.AddMatch(rule))
            self._hold_shutdown(bus)
            address = DBusAddress(session, BUS, f"{BUS}.Session")
            locked = bus.send_and_get_reply(Properties(address).get("LockedHint")).body[0][1]
            if locked:
                self._player.set_locked(True)
            log.info("watching %s", session)
            while True:
                self._handle(bus, bus.receive())

    def _session(self, bus: DBusConnection) -> str:
        """The graphical session of this user: a service has none of its own."""
        reply = bus.send_and_get_reply(new_method_call(MANAGER, "GetUser", "u", (os.getuid(),)))
        user = DBusAddress(reply.body[0], BUS, f"{BUS}.User")
        while True:
            display = bus.send_and_get_reply(Properties(user).get("Display")).body[0][1]
            if display[0]:
                return display[1]
            time.sleep(5)

    def _hold_shutdown(self, bus: DBusConnection) -> None:
        """Ask logind for a few seconds to say goodbye before it goes down."""
        if self._inhibitor is None:
            what = ("shutdown:sleep", "Lucarne", "Turn the MiniToo off", "delay")
            reply = bus.send_and_get_reply(new_method_call(MANAGER, "Inhibit", "ssss", what))
            self._inhibitor = reply.body[0].to_raw_fd()

    def _release_shutdown(self) -> None:
        if self._inhibitor is not None:
            os.close(self._inhibitor)
            self._inhibitor = None

    def _handle(self, bus: DBusConnection, message: Message) -> None:
        member = message.header.fields.get(3)  # HeaderFields.member
        body: Any = message.body
        if member == "PropertiesChanged" and "LockedHint" in body[1]:
            self._player.set_locked(body[1]["LockedHint"][1])
        elif member == "PrepareForShutdownWithMetadata":
            # Arrives just before PrepareForShutdown, and says why.
            self._reboot = body[1].get("type", ("s", ""))[1] in ("reboot", "soft-reboot", "kexec")
        elif member == "PrepareForShutdown" and body[0]:
            self._player.leave(goodbye_for(self._power_off(), self._reboot))
            self._release_shutdown()
        elif member == "PrepareForSleep" and body[0]:
            self._player.leave(Goodbye.SCREEN_OFF)
            self._release_shutdown()
        elif member in ("PrepareForSleep", "PrepareForShutdown"):
            self._hold_shutdown(bus)
            self._player.come_back()
