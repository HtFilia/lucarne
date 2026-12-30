"""The local web page and its JSON API. Reachable from this computer only."""

import json
import logging
import threading
from dataclasses import asdict
from functools import lru_cache
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from . import forecast
from .art.overlay import Claude
from .art.sky import Weather
from .cli import HOST, PORT
from .gallery import MAX_IMPORT_BYTES, Gallery, as_animation
from .player import Player
from .settings import SettingsFile

log = logging.getLogger(__name__)

EDITABLE = {
    "hidden", "brightness", "show_clock", "show_claude", "place", "rotate_minutes",
    "lock_minutes", "off_from", "off_until", "power_off_at_shutdown",
}  # fmt: skip


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        player: Player,
        settings: SettingsFile,
        gallery: Gallery,
        weather: forecast.WeatherWatch,
        port: int = PORT,
    ) -> None:
        super().__init__((HOST, port), Handler)
        self.player = player
        self.settings = settings
        self.gallery = gallery
        self.weather = weather
        self.preview = lru_cache(maxsize=64)(self._preview)
        self._drawing = threading.Lock()
        self.quit = threading.Event()

    def _preview(self, key: str, weather: Weather) -> bytes:
        with self._drawing:
            return as_animation(self.gallery.loop(key, weather))

    def state(self) -> dict[str, Any]:
        settings = self.settings.current
        status = self.player.status
        return {
            "status": asdict(status),
            "settings": asdict(settings),
            "weathers": list(Weather),
            "scenes": [
                {
                    "key": scene.key,
                    "name": scene.name,
                    "about": scene.about,
                    "follows_weather": scene.follows_weather,
                    "imported": self.gallery.is_imported(scene.key),
                    "hidden": scene.key in settings.hidden,
                }
                for scene in self.gallery.scenes
            ],
        }


class Handler(BaseHTTPRequestHandler):
    server: Server  # pyrefly: ignore
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        log.debug(format, *args)

    def _answer(
        self,
        body: bytes,
        kind: str = "application/json",
        status: HTTPStatus = HTTPStatus.OK,
        cache: bool = False,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=3600" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, value: Any, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._answer(json.dumps(value).encode(), status=status)

    def _refuse(self, status: HTTPStatus, why: str) -> None:
        self.close_connection = True  # a body may still be unread
        self._json({"error": why}, status)

    def _is_local(self) -> bool:
        """Blocks other websites: neither their name nor their pages get in."""
        port = self.server.server_address[1]
        ours = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in ours and (
            origin is None or origin.removeprefix("http://") in ours
        )

    def do_GET(self) -> None:
        if not self._is_local():
            return self._refuse(HTTPStatus.FORBIDDEN, "this page is only for this computer")
        url = urlsplit(self.path)
        query = {name: values[0] for name, values in parse_qs(url.query).items()}
        if url.path == "/":
            page = resources.files("lucarne").joinpath("page.html").read_bytes()
            return self._answer(page, "text/html; charset=utf-8")
        if url.path == "/api/state":
            return self._json(self.server.state())
        if url.path == "/screen.png":
            return self._answer(as_animation(self.server.player.picture()), "image/png")
        if url.path == "/api/places":
            try:
                return self._json(forecast.find_places(query.get("name", "")))
            except OSError, ValueError, KeyError:
                return self._refuse(HTTPStatus.BAD_GATEWAY, "Open-Meteo didn't answer")
        if url.path.startswith("/preview/"):
            key = unquote(url.path.removeprefix("/preview/")).removesuffix(".png")
            if key in self.server.gallery:
                own = self.server.gallery[key].own_weather
                try:
                    weather = Weather(query.get("weather") or own)
                except ValueError:
                    return self._refuse(HTTPStatus.BAD_REQUEST, "unknown weather")
                drawing = self.server.preview(key, weather)
                # A new import may reuse the name of a deleted one.
                kept = not self.server.gallery.is_imported(key)
                return self._answer(drawing, "image/png", cache=kept)
        return self._refuse(HTTPStatus.NOT_FOUND, "nothing here")

    def do_POST(self) -> None:
        if not self._is_local():
            return self._refuse(HTTPStatus.FORBIDDEN, "this page is only for this computer")
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_IMPORT_BYTES:
            return self._refuse(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "30 MB at most")
        body = self.rfile.read(length)
        url = urlsplit(self.path)
        if url.path == "/api/quit":
            self._json({})  # first: the program ends right after
            self.server.quit.set()
            return
        try:
            if url.path == "/api/import":
                name = parse_qs(url.query).get("name", ["Picture"])[0]
                scene = self.server.gallery.add(name, body)
                self.server.player.show(scene.key)
            else:
                self._act(url.path, json.loads(body or b"{}"))
        except KeyError as error:
            return self._refuse(HTTPStatus.NOT_FOUND, f"unknown: {error}")
        except (ValueError, TypeError) as error:
            return self._refuse(HTTPStatus.BAD_REQUEST, str(error))
        return self._json(self.server.state())

    def _act(self, path: str, wish: dict[str, Any]) -> None:
        player = self.server.player
        if path == "/api/show":
            player.show(wish["scene"])
        elif path == "/api/step":
            player.step(int(wish.get("count", 1)))
        elif path == "/api/weather":
            player.try_weather(Weather(wish["weather"]) if wish["weather"] else None)
        elif path == "/api/claude":
            player.set_claude(str(wish.get("session", "")), Claude(wish["state"]))
        elif path == "/api/settings":
            if unknown := set(wish) - EDITABLE:
                raise ValueError(f"can't change {', '.join(sorted(unknown))}")
            self.server.settings.update(**wish)
            if "place" in wish:
                self.server.weather.refresh()
        elif path == "/api/remove":
            self.server.gallery.remove(wish["scene"])
            if self.server.settings.current.scene == wish["scene"]:
                player.show(self.server.gallery.scenes[0].key)
            self.server.preview.cache_clear()
        else:
            raise KeyError(path)
