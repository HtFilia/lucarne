"""Current weather from Open-Meteo (no account, no key).

It only ever receives the coordinates of the chosen town, rounded to about
10 km. Without a town, nothing is requested at all.
"""

import json
import logging
import threading
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from .art.sky import Weather
from .settings import Place, SettingsFile

log = logging.getLogger(__name__)

REFRESH_SECONDS = 15 * 60
RETRY_SECONDS = 2 * 60


def _get(url: str, **parameters: Any) -> dict[str, Any]:
    query = urllib.parse.urlencode(parameters)
    with urllib.request.urlopen(f"{url}?{query}", timeout=10) as answer:
        return json.load(answer)


def find_places(name: str) -> list[dict[str, Any]]:
    """Towns with that name, best match first."""
    found = _get("https://geocoding-api.open-meteo.com/v1/search", name=name, count=6)
    return [
        {
            "name": place["name"],
            "region": ", ".join(filter(None, (place.get("admin1"), place.get("country")))),
            "latitude": round(place["latitude"], 1),
            "longitude": round(place["longitude"], 1),
        }
        for place in found.get("results", [])
    ]


def from_code(code: int) -> Weather:
    """WMO weather code to one of the six weathers that scenes can draw."""
    if code >= 95:
        return Weather.STORM
    if code in (71, 73, 75, 77, 85, 86):
        return Weather.SNOW
    if code >= 51:
        return Weather.RAIN
    if code in (45, 48):
        return Weather.FOG
    return Weather.CLOUDS if code in (2, 3) else Weather.CLEAR


def current_weather(place: Place) -> Weather:
    answer = _get(
        "https://api.open-meteo.com/v1/forecast",
        latitude=round(place.latitude, 1),
        longitude=round(place.longitude, 1),
        current="weather_code",
    )
    return from_code(int(answer["current"]["weather_code"]))


class WeatherWatch(threading.Thread):
    """Tells `on_change` about the weather, now and every quarter of an hour."""

    def __init__(self, settings: SettingsFile, on_change: Callable[[Weather], None]) -> None:
        super().__init__(name="weather", daemon=True)
        self._settings = settings
        self._on_change = on_change
        self._refresh = threading.Event()

    def refresh(self) -> None:
        """Look again now, for example because the town changed."""
        self._refresh.set()

    def run(self) -> None:
        while True:
            self._refresh.clear()
            pause = REFRESH_SECONDS
            place = self._settings.current.place
            if place is None:
                self._on_change(Weather.CLEAR)
            else:
                try:
                    weather = current_weather(place)
                except (OSError, ValueError, KeyError) as error:
                    # Keep the last known weather: a gap in the network isn't news.
                    log.warning("no weather: %s", error)
                    pause = RETRY_SECONDS
                else:
                    log.info("weather: %s", weather)
                    self._on_change(weather)
            self._refresh.wait(pause)
