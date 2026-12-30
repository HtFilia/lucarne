"""The MiniToo's wire format: command frames, replies and picture payloads.

Everything here is pure bytes-in, bytes-out, so it runs without a device.
"""

import json
import struct
from collections.abc import Iterator, Sequence
from compression import zstd
from dataclasses import dataclass
from typing import Any

import numpy as np

WIDTH, HEIGHT = 160, 128
MAX_FRAMES = 255
CHUNK = 256

JSON = 0x01
LIVE_PICTURE = 0x8B
EXTENDED = 0xBD
POWER_OFF = 0xFB

# Sub-commands of EXTENDED.
PICTURE_DONE = 0x13
FACE_WANTED = 0x2A
SCREEN = 0x2F

# Some commands freeze the MiniToo until a 15 s hard reset (0x40, 0xA3, 0xA4,
# 0xAD, 0xAE), others reboot it or start a firmware update. Only what is
# listed here can be sent at all.
ALLOWED = {JSON, LIVE_PICTURE, POWER_OFF}
ALLOWED_EXTENDED = {SCREEN}
ALLOWED_JSON = {"Channel/DeviceGetMyClock", "Channel/SetBrightness"}


class UnsafeCommand(ValueError):
    """The command isn't on the list of commands known to be harmless."""


def command(opcode: int, body: bytes = b"") -> bytes:
    """Wrap one command: 01 | length | opcode body | checksum | 02."""
    allowed = opcode in ALLOWED or (opcode == EXTENDED and body[:1] and body[0] in ALLOWED_EXTENDED)
    if not allowed:
        raise UnsafeCommand(f"0x{opcode:02X} {body[:4].hex(' ')}")
    inner = struct.pack("<HB", len(body) + 3, opcode) + body
    return b"\x01" + inner + struct.pack("<H", sum(inner) & 0xFFFF) + b"\x02"


def json_command(name: str, **fields: Any) -> bytes:
    if name not in ALLOWED_JSON:
        raise UnsafeCommand(name)
    text = json.dumps({"Command": name, **fields}, separators=(",", ":"))
    return command(JSON, text.encode())


@dataclass(frozen=True)
class Reply:
    opcode: int
    data: bytes

    def json(self) -> dict[str, Any]:
        """The JSON body, or an empty dict if this isn't a JSON message."""
        if self.opcode != JSON:
            return {}
        try:
            value = json.loads(self.data)
        except ValueError:
            return {}
        return value if isinstance(value, dict) else {}


class ReplyParser:
    """Cuts the received byte stream into replies, skipping damaged ones."""

    def __init__(self) -> None:
        self._buffer = b""

    def feed(self, data: bytes) -> Iterator[Reply]:
        self._buffer += data
        while (start := self._buffer.find(b"\x01")) >= 0:
            self._buffer = self._buffer[start:]
            if len(self._buffer) < 3:
                return
            total = struct.unpack_from("<H", self._buffer, 1)[0] + 4
            if len(self._buffer) < total:
                return
            raw = self._buffer[:total]
            checksum = struct.unpack_from("<H", raw, total - 3)[0] if total >= 7 else -1
            if raw[-1] != 2 or sum(raw[1:-3]) & 0xFFFF != checksum:
                self._buffer = self._buffer[1:]
                continue
            self._buffer = self._buffer[total:]
            body = raw[3:-3]
            if len(body) >= 3 and body[0] == 0x04 and body[2] == 0x55:
                yield Reply(body[1], body[3:])
            else:
                yield Reply(body[0], body[1:])
        self._buffer = b""


def encode_picture(frames: Sequence[np.ndarray], ms: int, level: int = 19) -> bytes:
    """Lossless payload: a header, then one zstd stream of all the RGB frames."""
    if not 1 <= len(frames) <= MAX_FRAMES:
        raise ValueError(f"{len(frames)} frames, the MiniToo takes 1 to {MAX_FRAMES}")
    for frame in frames:
        if frame.shape != (HEIGHT, WIDTH, 3) or frame.dtype != np.uint8:
            raise ValueError(f"frame is {frame.shape} {frame.dtype}")
    # The device decodes with a 128 KiB window: a larger one shows black.
    options: dict[int, int] = {
        zstd.CompressionParameter.compression_level: level,
        zstd.CompressionParameter.window_log: 17,
        zstd.CompressionParameter.checksum_flag: 0,
        zstd.CompressionParameter.content_size_flag: 1,
    }
    packed = zstd.compress(b"".join(frame.tobytes() for frame in frames), options=options)
    return struct.pack(">BBHBBI", 0x25, len(frames), ms, 8, 10, len(packed)) + packed
