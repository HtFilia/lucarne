"""What a scene is, and what it can react to."""

from collections.abc import Callable
from dataclasses import dataclass

from .canvas import Colour, Picture
from .sky import Weather


@dataclass(frozen=True)
class Loop:
    frames: list[Picture]
    ms: int


@dataclass(frozen=True)
class ClockSpot:
    """Where the time goes: a place in the picture that stays quiet."""

    x: int
    y: int
    colour: Colour
    shadow: Colour | None
    size: str = "large"  # "large" (sky), "small" (on an object)


@dataclass(frozen=True)
class Scene:
    key: str
    name: str
    about: str
    draw: Callable[[Weather], Loop]
    clock: ClockSpot
    lantern: tuple[int, int]  # top left of the 5x7 Claude Code lantern
    follows_weather: bool = True
    own_weather: Weather = Weather.CLEAR  # when the real one is unknown
