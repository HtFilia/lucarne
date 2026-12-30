"""A hidden window receives Windows' lock, sleep and shutdown messages."""

import ctypes
import logging
import sys
import threading
from collections.abc import Callable

from ..player import Goodbye, Player
from . import goodbye_for

log = logging.getLogger(__name__)

WM_DESTROY = 0x0002
WM_QUERYENDSESSION = 0x0011
WM_ENDSESSION = 0x0016
WM_POWERBROADCAST = 0x0218
WM_WTSSESSION_CHANGE = 0x02B1
PBT_APMSUSPEND = 0x0004
PBT_APMRESUMEAUTOMATIC = 0x0012
WTS_SESSION_LOCK = 0x7
WTS_SESSION_UNLOCK = 0x8
ENDSESSION_LOGOFF = 0x80000000


class WindowsDesk(threading.Thread):
    """The window lives in this thread, which must also pump its messages."""

    def __init__(self, player: Player, power_off_at_shutdown: Callable[[], bool]) -> None:
        super().__init__(name="desk", daemon=True)
        self._player = player
        self._power_off = power_off_at_shutdown
        self.window: int | None = None
        self.ready = threading.Event()

    def handle(self, message: int, wparam: int, lparam: int) -> bool:
        """True if the message was one of ours."""
        if message == WM_WTSSESSION_CHANGE and wparam in (WTS_SESSION_LOCK, WTS_SESSION_UNLOCK):
            self._player.set_locked(wparam == WTS_SESSION_LOCK)
        elif message == WM_ENDSESSION and wparam:
            # Logging out is told apart from a shutdown, but a restart isn't.
            stays = bool(lparam & ENDSESSION_LOGOFF)
            self._player.leave(goodbye_for(self._power_off(), reboot=stays))
        elif message == WM_POWERBROADCAST and wparam == PBT_APMSUSPEND:
            self._player.leave(Goodbye.SCREEN_OFF, seconds=1.5)
        elif message == WM_POWERBROADCAST and wparam == PBT_APMRESUMEAUTOMATIC:
            self._player.come_back()
        else:
            return False
        return True

    def run(self) -> None:
        if sys.platform != "win32":
            return
        from ctypes import wintypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        wtsapi32 = ctypes.WinDLL("wtsapi32", use_last_error=True)
        result = ctypes.c_ssize_t
        procedure = ctypes.WINFUNCTYPE(
            result, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        )

        class WindowClass(ctypes.Structure):
            _fields_ = [
                ("style", wintypes.UINT),
                ("procedure", procedure),
                ("class_extra", ctypes.c_int),
                ("window_extra", ctypes.c_int),
                ("instance", wintypes.HINSTANCE),
                ("icon", wintypes.HANDLE),
                ("cursor", wintypes.HANDLE),
                ("background", wintypes.HANDLE),
                ("menu_name", wintypes.LPCWSTR),
                ("class_name", wintypes.LPCWSTR),
            ]

        # Without these, 64-bit handles are cut to 32 bits.
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
        kernel32.GetModuleHandleW.restype = wintypes.HMODULE
        user32.RegisterClassW.argtypes = [ctypes.POINTER(WindowClass)]
        user32.RegisterClassW.restype = wintypes.ATOM
        user32.CreateWindowExW.argtypes = [
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
        ]  # fmt: skip
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.DefWindowProcW.argtypes = [
            wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
        ]  # fmt: skip
        user32.DefWindowProcW.restype = result
        user32.GetMessageW.argtypes = [
            ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT,
        ]  # fmt: skip
        user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
        wtsapi32.WTSRegisterSessionNotification.argtypes = [wintypes.HWND, wintypes.DWORD]

        def receive(window: int, message: int, wparam: int, lparam: int) -> int:
            if message == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            if message == WM_QUERYENDSESSION:
                return 1
            try:
                if self.handle(message, wparam, lparam):
                    return 0
            except Exception:
                log.exception("message 0x%04X", message)
            return user32.DefWindowProcW(window, message, wparam, lparam)

        keep = procedure(receive)  # or it is collected while Windows still calls it
        instance = kernel32.GetModuleHandleW(None)
        window_class = WindowClass(procedure=keep, instance=instance, class_name="LucarneDesk")
        if not user32.RegisterClassW(ctypes.byref(window_class)):
            raise ctypes.WinError(ctypes.get_last_error())
        # Never shown, but not "message-only": those get no broadcasts.
        self.window = user32.CreateWindowExW(
            0, "LucarneDesk", "Lucarne", 0, 0, 0, 0, 0, None, None, instance, None
        )
        if not self.window:
            raise ctypes.WinError(ctypes.get_last_error())
        if not wtsapi32.WTSRegisterSessionNotification(self.window, 0):
            log.warning("no lock events: %s", ctypes.WinError(ctypes.get_last_error()))
        self.ready.set()
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.DispatchMessageW(ctypes.byref(message))
