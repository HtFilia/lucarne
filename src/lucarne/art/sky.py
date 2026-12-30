"""Weather, drawn: the light it gives, clouds, fog, rain, snow and lightning.

A scene stays the same place in every weather. It is drawn in its own colours,
toned, then these layers go between its planes. All of them loop over 0..1.
"""

import math
import random
from enum import StrEnum

import numpy as np

from .canvas import (
    TAU,
    THRESHOLD,
    XX,
    YY,
    Colour,
    H,
    Mask,
    Picture,
    W,
    line,
    put,
    ramp,
    rect,
    rgb,
    triangle_wave,
)


class Weather(StrEnum):
    CLEAR = "clear"
    CLOUDS = "clouds"
    FOG = "fog"
    RAIN = "rain"
    SNOW = "snow"
    STORM = "storm"

    @property
    def wet(self) -> bool:
        return self in (Weather.RAIN, Weather.STORM)


# Saturation kept, tint of the grey that replaces the rest, brightness.
LIGHT: dict[Weather, tuple[float, tuple[float, float, float], float]] = {
    Weather.CLEAR: (1.0, (1.0, 1.0, 1.0), 1.0),
    Weather.CLOUDS: (0.68, (1.00, 0.97, 1.06), 0.94),
    Weather.FOG: (0.52, (1.02, 1.00, 1.05), 1.02),
    Weather.RAIN: (0.50, (0.90, 0.96, 1.16), 0.80),
    Weather.SNOW: (0.50, (0.98, 1.00, 1.12), 1.04),
    Weather.STORM: (0.45, (0.86, 0.92, 1.18), 0.66),
}


def tone(image: Picture, weather: Weather) -> Picture:
    """The same picture in that weather's light. One colour in, one colour out."""
    if weather is Weather.CLEAR:
        return image.copy()
    keep, tint, gain = LIGHT[weather]
    values = image.astype(float)
    grey = values @ np.array([0.30, 0.55, 0.15])
    toned = keep * values + (1 - keep) * grey[..., None] * np.array(tint)
    return np.clip(np.round(toned * gain), 0, 255).astype(np.uint8)


def tone_colour(colour: Colour, weather: Weather) -> Colour:
    red, green, blue = tone(np.array([[colour]], np.uint8), weather)[0, 0]
    return int(red), int(green), int(blue)


def cloud_mask(cx: float, cy: float, size: float, seed: int) -> Mask:
    """A flat-bottomed cumulus made of discs."""
    noise = random.Random(seed)
    mask = np.zeros((H, W), bool)
    for k in range(7):
        q = (k - 3) / 3
        x = cx + q * size * 1.25 + noise.uniform(-1, 1)
        r = size * (0.62 - 0.34 * abs(q) + noise.uniform(-0.05, 0.08))
        mask |= (XX - x) ** 2 + ((YY - (cy - r * 0.42)) * 1.25) ** 2 <= r * r
    return mask & (cy >= YY)


def clouds(image: Picture, p: float, where: Mask, colours: list[Colour], spec: str) -> None:
    """Drift a few clouds inside `where`. `colours` is shade, body, light."""
    shade, body, light = colours
    layouts = {
        "few": [(30, 34, 13, 1, 0.0), (104, 24, 16, 2, 0.4), (150, 44, 10, 3, 0.7)],
        "deck": [
            (4, 20, 20, 4, 0.0), (48, 15, 22, 5, 0.3), (92, 21, 21, 6, 0.55),
            (138, 16, 23, 7, 0.8), (26, 33, 14, 8, 0.2), (76, 37, 13, 9, 0.7),
            (122, 34, 15, 10, 0.45), (158, 39, 12, 11, 0.9),
        ],
    }  # fmt: skip
    if spec == "deck":
        top = where & (12 + 2 * triangle_wave(XX / 31) > YY)
        image[top] = body
    for x, y, size, seed, phase in layouts[spec]:
        drift = 3.0 * math.sin(TAU * (p + phase))
        mask = cloud_mask(x + drift, y, size, seed) & where
        lit = cloud_mask(x + drift - 1.5, y - size * 0.22, size * 0.86, seed) & where
        image[mask] = shade
        image[mask & lit] = body
        crest = mask & ~np.roll(mask, 1, axis=0)
        image[crest & (y - size * 0.25 > YY)] = light


def fog(image: Picture, p: float, top: int, bottom: int, colour: Colour, density: float) -> None:
    """A bank of mist, swaying: four strengths, dithered only where they meet."""
    middle, half = (top + bottom) / 2, (bottom - top) / 2
    wave = 2.2 * np.sin(TAU * (XX / 80 + p)) + 1.6 * np.sin(TAU * (XX / 40 - p + 0.3))
    strength = np.clip((1 - np.abs(YY - middle + wave) / half) * density, 0, 0.95) * 4
    level = np.floor(strength)
    level += (strength - level - 0.5) * 2 + 0.5 > THRESHOLD
    share = (level / 4)[..., None]
    image[:] = np.round(image * (1 - share) + np.array(colour) * share).astype(np.uint8)


class Falling:
    """Rain or snow in depth layers; every particle ends where another starts."""

    def __init__(self, weather: Weather, seed: int = 3, amount: float = 1.0) -> None:
        noise = random.Random(seed)
        self.snow = weather is Weather.SNOW
        heavy = 1.5 if weather is Weather.STORM else 1.0
        count = int((86 if self.snow else 74) * amount * heavy)
        self.drops = [
            (
                noise.uniform(0, W + 30),
                noise.random(),
                noise.choice([0, 0, 1, 1, 2]),
                noise.random(),
            )
            for _ in range(count)
        ]
        self.slant = 0.42 if weather is Weather.STORM else 0.24

    def draw(
        self, image: Picture, p: float, colours: list[Colour], where: Mask | None = None
    ) -> None:
        """`colours` goes from far to near."""
        layer = image if where is None else image.copy()
        for x, phase, depth, sway in self.drops:
            if self.snow:
                y = ((phase + (1 + depth // 2) * p) % 1) * (H + 8) - 4
                x = (x + 3 * math.sin(TAU * (p + sway)) - 0.12 * y) % (W + 4) - 2
                put(layer, x, y, colours[depth])
                if depth == 2:
                    put(layer, x + 1, y, colours[2])
                    put(layer, x, y + 1, colours[1])
                    put(layer, x + 1, y + 1, colours[1])
            else:
                y = ((phase + (5 + 2 * depth) * p) % 1) * (H + 16) - 12
                for step in range(3 + 2 * depth):
                    put(layer, x - (y + step) * self.slant, y + step, colours[depth])
        if where is not None:
            image[where] = layer[where]


def ripples(image: Picture, p: float, top: int, colour: Colour, seed: int = 9) -> None:
    """Rings opening where drops hit the water."""
    noise = random.Random(seed)
    for _ in range(34):
        x, depth, phase = noise.uniform(0, W), noise.random(), noise.random()
        y = top + 3 + (H - top - 5) * depth
        q = (phase + 4 * p) % 1
        if q < 0.55:
            half = 1 + q * (3 + 6 * depth)
            if q < 0.18:
                put(image, x, y - 1, colour)
            else:
                rect(image, x - half, y, x - half + 1 + depth, y, colour)
                rect(image, x + half - 1 - depth, y, x + half, y, colour)


def lightning(image: Picture, x: float, top: int, bottom: int, colour: Colour, seed: int) -> None:
    noise = random.Random(seed)
    y = float(top)
    while y < bottom:
        nx, ny = x + noise.uniform(-7, 6), y + noise.uniform(5, 9)
        line(image, x, y, nx, ny, colour)
        if noise.random() < 0.3:
            line(image, nx, ny, nx + noise.uniform(4, 9), ny + noise.uniform(3, 7), colour)
        x, y = nx, ny


HAZE = {
    Weather.CLOUDS: rgb("#A58FA6"),
    Weather.FOG: rgb("#B5A6B6"),
    Weather.RAIN: rgb("#62607A"),
    Weather.SNOW: rgb("#A9A3B8"),
    Weather.STORM: rgb("#46465E"),
}
CLOUDS = {
    Weather.CLOUDS: ramp("#6F5F7F", "#927C95", "#C9A9AE"),
    Weather.RAIN: ramp("#3E3D55", "#4C4A64", "#63607A"),
    Weather.STORM: ramp("#292A3F", "#34344B", "#4A495F"),
    Weather.SNOW: ramp("#746F8A", "#8B859E", "#ABA4B8"),
}
DROPS = {
    Weather.RAIN: ramp("#5E607E", "#7C80A0", "#A6ACC8"),
    Weather.STORM: ramp("#4F5170", "#6C7092", "#989EBC"),
    Weather.SNOW: ramp("#B9B2C8", "#DAD4E2", "#FBF6F4"),
}


class Air:
    """One weather's layers for a landscape: behind, between and in front."""

    def __init__(
        self,
        weather: Weather,
        frames: int,
        clouds: list[Colour] | None = None,
        haze: Colour | None = None,
    ) -> None:
        self.weather = weather
        self.shades = clouds or CLOUDS.get(weather)
        self.haze = haze or HAZE.get(weather)
        self.drops = DROPS.get(weather, [])
        falls = weather.wet or weather is Weather.SNOW
        self._far = Falling(weather) if falls else None
        self._near = Falling(weather, seed=8, amount=0.18) if falls else None
        start = frames * 5 // 8
        self._flashes = (start, start + 1, start + 4) if weather is Weather.STORM else ()

    def light(self, code: str) -> Colour:
        """A colour of the scene, in this weather's light."""
        return tone_colour(rgb(code), self.weather)

    def behind(self, image: Picture, t: int, p: float, horizon: int, bolt: int) -> None:
        """Clouds above the horizon, and now and then a flash at x = `bolt`."""
        if self.weather is Weather.CLEAR or self.weather is Weather.FOG or not self.shades:
            return
        layout = "few" if self.weather is Weather.CLOUDS else "deck"
        clouds(image, p, horizon > YY, self.shades, layout)
        if t in self._flashes:
            image[:horizon] = np.clip(image[:horizon].astype(int) + 46, 0, 255)
            lightning(image, bolt, 24, horizon - 18, rgb("#F4EEFA"), 5)

    def between(
        self, image: Picture, p: float, top: int, bottom: int, usual: float, foggy: float
    ) -> None:
        """Mist between two planes; `foggy` is its density in real fog."""
        density = foggy if self.weather is Weather.FOG else usual
        if self.haze and self.weather is not Weather.CLEAR and density:
            fog(image, p, top, bottom, self.haze, density)

    def fall(self, image: Picture, p: float, bottom: int = H) -> None:
        """Rain or snow, down to `bottom`."""
        if self._far:
            self._far.draw(image, p, self.drops, bottom > YY)

    def in_front(self, image: Picture, p: float) -> None:
        """The few drops that are closest."""
        if self._near:
            self._near.draw(image, p, [self.drops[1], self.drops[2], self.drops[2]])
