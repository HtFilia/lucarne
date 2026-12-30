"""One Bluetooth connection to the MiniToo.

A single thread owns a Link: nothing here is locked. Replies that a transfer
doesn't use are kept for the next poll(), so a joystick move is never lost.
"""

import socket
import struct
import time
from collections.abc import Callable
from typing import Protocol

from . import protocol
from .protocol import CHUNK, Reply

RFCOMM_CHANNEL = 1
CONNECT_TIMEOUT = 12.0
READY_TIMEOUT = 3.0
DONE_TIMEOUT = 8.0


class LinkError(Exception):
    """The MiniToo is unreachable, went away or didn't answer as expected."""


class Transport(Protocol):
    def settimeout(self, value: float | None, /) -> None: ...
    def sendall(self, data: bytes, /) -> None: ...
    def recv(self, size: int, /) -> bytes: ...
    def close(self) -> None: ...


def bluetooth_socket(mac: str) -> Transport:
    if not hasattr(socket, "AF_BLUETOOTH"):
        raise LinkError(
            "this Python was built without Bluetooth sockets (uv's Linux builds are): "
            "use the system Python"
        )
    sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
    sock.settimeout(CONNECT_TIMEOUT)
    try:
        sock.connect((mac, RFCOMM_CHANNEL))
    except OSError as error:
        sock.close()
        raise LinkError(f"can't connect: {error}") from error
    return sock


class Link:
    def __init__(self, transport: Transport) -> None:
        self._transport = transport
        self._parser = protocol.ReplyParser()
        self._waiting: list[Reply] = []

    @classmethod
    def open(cls, mac: str) -> Link:
        return cls(bluetooth_socket(mac))

    def close(self) -> None:
        self._transport.close()

    def send(self, frame: bytes) -> None:
        try:
            self._transport.settimeout(CONNECT_TIMEOUT)
            self._transport.sendall(frame)
        except OSError as error:
            raise LinkError(f"the connection dropped: {error}") from error

    def _receive(self, seconds: float) -> list[Reply]:
        """Whatever arrives in one read, or nothing once the time is up."""
        try:
            self._transport.settimeout(max(seconds, 0.001))
            data = self._transport.recv(4096)
        except TimeoutError:
            return []
        except OSError as error:
            raise LinkError(f"the connection dropped: {error}") from error
        if not data:
            raise LinkError("the MiniToo closed the connection")
        return list(self._parser.feed(data))

    def poll(self, seconds: float) -> list[Reply]:
        """Unsolicited messages: the ones set aside, else the next to arrive."""
        if self._waiting:
            waiting, self._waiting = self._waiting, []
            return waiting
        return self._receive(seconds)

    def wait(self, wanted: Callable[[Reply], bool], seconds: float) -> Reply | None:
        """The first matching reply; the others are kept for poll()."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            replies = self._receive(left)
            for index, reply in enumerate(replies):
                if wanted(reply):
                    self._waiting += replies[index + 1 :]
                    return reply
                self._waiting.append(reply)
        return None

    # --- Pictures ---------------------------------------------------------

    def show(self, payload: bytes, keep_going: Callable[[], bool] = lambda: True) -> bool:
        """Play a picture now. It isn't stored: another view replaces it.

        False if `keep_going` asked to stop on the way.
        """
        total = struct.pack("<I", len(payload))
        chunks = [payload[at : at + CHUNK] for at in range(0, len(payload), CHUNK)]

        def send_chunk(index: int) -> None:
            header = b"\x01" + total + struct.pack("<H", index)
            self.send(protocol.command(protocol.LIVE_PICTURE, header + chunks[index]))

        def is_ready(reply: Reply) -> bool:
            return reply.opcode == protocol.LIVE_PICTURE and reply.data[:1] == b"\x00"

        def asks_again(reply: Reply) -> bool:
            asked = reply.opcode == protocol.LIVE_PICTURE and reply.data[:1] == b"\x01"
            return asked and len(reply.data) >= 3

        def is_done(reply: Reply) -> bool:
            done = bytes([protocol.PICTURE_DONE, 1])
            return reply.opcode == protocol.EXTENDED and reply.data[:2] == done

        self.send(protocol.command(protocol.LIVE_PICTURE, b"\x00" + total))
        if self.wait(is_ready, READY_TIMEOUT) is None:
            raise LinkError("the MiniToo didn't accept the picture")
        for index in range(len(chunks)):
            if not keep_going():
                return False
            send_chunk(index)
        while (reply := self.wait(lambda r: is_done(r) or asks_again(r), DONE_TIMEOUT)) is not None:
            if is_done(reply):
                return True
            index = struct.unpack_from("<H", reply.data, 1)[0]
            if index < len(chunks):
                send_chunk(index)
        raise LinkError("the MiniToo didn't confirm the picture")

    # --- Settings ---------------------------------------------------------

    def screen(self, on: bool) -> None:
        self.send(protocol.command(protocol.EXTENDED, bytes([protocol.SCREEN, on])))

    def set_brightness(self, percent: int) -> None:
        self.send(
            protocol.json_command("Channel/SetBrightness", Brightness=max(0, min(100, percent)))
        )

    def power_off(self) -> None:
        """Shut the MiniToo down. Only its own button starts it again."""
        self.send(protocol.command(protocol.POWER_OFF))

    def set_joystick_faces(self, clock_ids: list[int]) -> None:
        """The faces that the joystick steps through, up and down, in order."""
        self.send(
            protocol.json_command("Channel/DeviceGetMyClock", IsAppCommand=1, ClockList=clock_ids)
        )

    @staticmethod
    def wanted_face(reply: Reply) -> int | None:
        """The clock face the joystick landed on, when the device lacks it."""
        if reply.opcode != protocol.EXTENDED or len(reply.data) < 5:
            return None
        if reply.data[0] != protocol.FACE_WANTED:
            return None
        return struct.unpack_from("<I", reply.data, 1)[0]
