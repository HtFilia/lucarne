"""Starts every part of the app and stops them in order."""

import logging
import signal
import sys
import threading
from logging.handlers import RotatingFileHandler

from . import desk
from .forecast import WeatherWatch
from .gallery import Gallery
from .player import Goodbye, Player
from .settings import SettingsFile, data_folder
from .web import HOST, PORT, Server

log = logging.getLogger(__name__)


def run(log_to_file: bool) -> None:
    handler: logging.Handler = logging.StreamHandler()
    if log_to_file or sys.stderr is None:
        data_folder().mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            data_folder() / "lucarne.log", maxBytes=500_000, backupCount=1, encoding="utf-8"
        )
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", handlers=[handler]
    )

    settings, gallery = SettingsFile(), Gallery()
    player = Player(settings, gallery)
    weather = WeatherWatch(settings, player.set_weather)
    try:
        server = Server(player, settings, gallery, weather)
    except OSError as error:
        sys.exit(f"port {PORT} is taken, is Lucarne already running? ({error})")
    player.start()
    weather.start()
    desk.watch(player, lambda: settings.current.power_off_at_shutdown)
    threading.Thread(target=server.serve_forever, name="web", daemon=True).start()
    log.info("web page: http://%s:%d", HOST, PORT)

    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), lambda *_: server.quit.set())
    while not server.quit.wait(1):  # short waits: Windows can't interrupt a long one
        pass
    # At shutdown the desk watcher has already said goodbye.
    if not player.is_gone:
        player.leave(Goodbye.SCREEN_OFF)
    log.info("stopped")
