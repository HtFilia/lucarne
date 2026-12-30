"""Tiny chalet: a piece of mountain on a tray, green or white with the season."""

import math
import random
from collections.abc import Callable

import numpy as np

from .canvas import (
    TAU,
    XX,
    YY,
    Colour,
    H,
    Picture,
    W,
    disc_mask,
    dithered,
    mixed,
    put,
    ramp,
    rect,
    rgb,
)
from .iso import Iso
from .scene import ClockSpot, Loop, Scene
from .sky import Falling, Weather, clouds, fog, tone_colour

SIZE = 66
PINES = [(5, 8, 25), (13, 3, 20), (3, 20, 21), (24, 3, 17), (60, 6, 22), (62, 17, 16), (4, 55, 19)]


def draw(weather: Weather) -> Loop:
    n = 40
    snowing = weather is Weather.SNOW
    base = _tray(weather)
    falls = weather.wet or snowing
    falling = Falling(weather, amount=1.1) if falls else None
    drops = (
        ramp("#8A90B0", "#B4BAD2", "#F6F4F8") if snowing else ramp("#5C648A", "#7C86AC", "#A8B2D0")
    )
    shades = ramp("#4A4A68", "#5C5C7C", "#787896")
    noise = random.Random(2)
    flies = [(noise.uniform(28, 128), noise.uniform(56, 100), noise.random()) for _ in range(9)]
    bank = disc_mask(80, 84, 74, 19)
    above = np.zeros((H, W), bool)
    above[:58] = True
    frames = []
    for t in range(n):
        p = t / n
        image = base.copy()
        _smoke(image, p)
        _cows(image, p, snowing)
        if weather in (Weather.CLOUDS, Weather.RAIN, Weather.STORM):
            light = ramp("#8E8CA8", "#B5B1C6", "#DDD8E2")
            clouds(image, p, above, light if weather is Weather.CLOUDS else shades, "few")
        if weather is Weather.STORM and t in (24, 25, 28):
            for step in range(20):
                put(image, 112 + (step // 5 % 2) * 4 - step * 0.4, 26 + step, rgb("#FFF3C4"))
        if weather is Weather.FOG:
            misty = image.copy()
            fog(misty, p, 64, 106, rgb("#A9A8BE"), 0.8)
            image[bank] = misty[bank]
        if falling:
            falling.draw(image, p, drops)
        elif weather is Weather.CLEAR:
            for x, y, k in flies:
                if math.sin(TAU * (p * 2 + k)) > 0.1:
                    fx = x + 4 * math.sin(TAU * (p + k))
                    put(image, fx, y + 2 * math.cos(TAU * (p + k)), rgb("#F8E9A0"))
        frames.append(image)
    return Loop(frames, 110)


def _tray(weather: Weather) -> Picture:
    snowing = weather is Weather.SNOW

    def lit(code: str) -> Colour:
        """Half of the weather's light: the tray stays the brightest thing."""
        real, toned = rgb(code), tone_colour(rgb(code), weather)
        if snowing or weather is Weather.CLEAR:
            return real
        return mixed(real, toned, 0.5)

    glow = np.clip(1 - np.hypot((XX - 80) * 0.8, YY - 66) / 96, 0, 1)
    image = dithered(3.0 * glow, ramp("#20263A", "#28304A", "#333C5A", "#3F496A"))
    iso = Iso(image, 80, 47)
    grass = [lit(code) for code in ("#7FA070", "#92B27C", "#A9C48C")]
    if snowing:
        grass = ramp("#D3D6E6", "#E6E6F0", "#F6F4F8")
    path = lit("#CDB391") if not snowing else rgb("#C2C3D8")
    water = [lit(code) for code in ("#6E9DB0", "#8DB9C6")]
    if snowing:
        water = ramp("#A9C3D6", "#C5D8E4")

    def ground(x: int, y: int) -> Colour:
        if ((x - 50) / 11) ** 2 + ((y - 50) / 9) ** 2 <= 1:  # pond
            return water[(x + 2 * y) % 9 == 0]
        if ((x - 50) / 12.5) ** 2 + ((y - 50) / 10.5) ** 2 <= 1:
            return lit("#B5A58E") if not snowing else rgb("#C2C3D8")
        track = 30 + 5 * math.sin(y / 9)
        if y > 36 and abs(x - track) < 2.6:
            return path
        tuft = (x * 7 + y * 13) % 17
        return grass[2 if tuft == 0 else 0 if tuft == 5 else 1]

    earth = [lit(code) for code in ("#8A6A54", "#70533F", "#5C4335")]

    def strata(a: int, z: int) -> Colour:
        if z >= 7:
            return grass[0]
        return earth[1 if (z + (a // 9) % 2) % 4 else 2]

    def strata_dark(a: int, z: int) -> Colour:
        if z >= 7:
            return mixed(grass[0], (0, 0, 0), 0.18)
        return earth[2] if (z + (a // 7) % 2) % 4 else mixed(earth[2], (0, 0, 0), 0.2)

    iso.box(0, 0, -9, SIZE, SIZE, 10, ground, strata, strata_dark)

    def spruce(x: int, y: int, height: int) -> None:
        cx, cy = iso.point(x, y, 1)
        tones = [lit(code) for code in ("#3C5A52", "#517465", "#6E937A")]
        shadow = disc_mask(cx + 3, cy, height * 0.3, height * 0.13)
        image[shadow] = (image[shadow] * 0.78).astype(np.uint8)
        rect(image, cx, cy - 3, cx + 1, cy, lit("#5C4335"))
        for step in range(height):
            row = cy - 3 - step
            half = (height - step) * 0.34 * (1.05 - 0.13 * (step % 5))
            for dx in range(-int(half), int(half) + 1):
                q = dx / max(1.0, half)
                tone = tones[2] if q < -0.3 else tones[1] if q < 0.35 else tones[0]
                if step % 5 == 0:
                    tone = tones[0]
                if snowing and step % 5 >= 3 and q < 0.5:
                    tone = rgb("#F6F4F8") if q < 0 else rgb("#D3D6E6")
                put(image, cx + dx, row, tone)

    for x, y, height in PINES:
        spruce(x, y, height)
    _chalet(iso, lit, snowing)
    # Fence along the front left, wood pile, and a post box on the path.
    for x in range(6, 26, 6):
        iso.box(x, 62, 1, 1, 1, 5, lit("#C9976B"), lit("#8E6448"), lit("#70533F"))
    for x in range(6, 25):
        iso.dot(x, 62, 4, lit("#B5835A"))
    spruce(61, 38, 15)
    return image


def _chalet(iso: Iso, lit: Callable[[str], Colour], snowing: bool) -> None:
    x, y, w, d, stone, wall = 15, 14, 27, 20, 6, 11
    wood, wood_low, wood_side = lit("#B07A52"), lit("#9A6844"), lit("#80553A")
    lamp = rgb("#F8CE8C")

    def front(a: int, z: int) -> Colour:  # looks left-down
        if z < stone:
            return lit("#B8AEB0") if (a // 4 + z // 2) % 2 else lit("#A59A9E")
        if stone <= z < stone + 6 and 4 <= a <= 8 or stone <= z < stone + 6 and 17 <= a <= 21:
            return lamp if a not in (6, 19) else lit("#70493A")
        return wood_low if z % 3 == 0 else wood

    def side(a: int, z: int) -> Colour:  # looks right-down
        if z < stone:
            return lit("#938890")
        if 7 <= a <= 11 and stone <= z < stone + 6:
            return lamp if a != 9 else lit("#5C3F33")
        return lit("#70493A") if z % 3 == 0 else wood_side

    iso.side_y(y + d - 1, x, w, 1, stone + wall, front)
    iso.side_x(x + w - 1, y, d, 1, stone + wall, side)
    # Door in the stone base.
    iso.side_y(y + d, x + 11, 5, 1, 7, lit("#70493A"))
    # Gable on the right-hand side, then the roof: ridge along x.
    eave = stone + wall + 1
    for a in range(d):
        rise = int((d / 2 - abs(a - d / 2 + 0.5)) * 0.8)
        for z in range(rise + 1):
            iso.dot(x + w - 1, y + a, eave + z, wood_side if z % 3 else lit("#70493A"))
    tiles = [lit(code) for code in ("#A85A4C", "#C06D58", "#8C4844")]
    if snowing:
        tiles = ramp("#E6E6F0", "#F8F6FA", "#C7CADC")
    for a in range(-3, d + 3):
        rise = (d / 2 - abs(a - d / 2 + 0.5)) * 0.8
        far = a < d / 2 - 0.5
        for b in range(-3, w + 3):
            shade = tiles[2] if far else tiles[0 if (a + b // 5) % 4 == 0 else 1]
            iso.dot(x + b, y + a, eave + 1 + rise, shade)
            iso.dot(x + b, y + a, eave + rise, shade)
    for b in range(-3, w + 3):
        iso.dot(x + b, y + d + 2, eave - 2, lit("#5C3F33"))
    iso.box(x + 18, y + 6, eave + 4, 4, 4, 8, lit("#8A7F88"), lit("#B8AEB0"), lit("#938890"))
    if snowing:
        iso.flat(x + 18, y + 6, 4, 4, eave + 12, rgb("#F8F6FA"))
    # Balcony with geraniums.
    for a in range(1, w - 1):
        iso.dot(x + a, y + d + 1, stone + 1, lit("#70493A"))
        iso.dot(x + a, y + d + 1, stone + 3, lit("#8E6448"))
        if a % 2 and not snowing:
            iso.dot(x + a, y + d + 1, stone + 4, rgb("#D9626B" if a % 4 == 1 else "#7FA070"))


def _smoke(image: Picture, p: float) -> None:
    for k in range(5):
        q = (p + k / 5) % 1
        x, y = 91 + 9 * q + 2 * math.sin(TAU * q), 33 - 26 * q
        ring = disc_mask(x, y, 1.4 + 2.6 * q)
        image[ring & ((XX + YY) % 2 == 0) if q > 0.6 else ring] = rgb(
            "#9A9BB4" if q < 0.5 else "#6C7190"
        )


def _cows(image: Picture, p: float, snowing: bool) -> None:
    """Two cows in summer; a snowman once it's white."""
    iso = Iso(image, 80, 47)
    if snowing:
        x, y = iso.point(54, 24, 1)
        for cy, r in ((-3, 4.4), (-9, 3.4), (-14, 2.6)):
            ball = disc_mask(x, y + cy, r)
            image[disc_mask(x, y + cy, r + 1)] = rgb("#8F96B8")
            image[ball] = rgb("#D3D6E6")
            image[ball & disc_mask(x - 1.2, y + cy - 0.8, r - 0.6)] = rgb("#FFFFFF")
        rect(image, x - 3, y - 12, x + 3, y - 11, rgb("#C0575A"))
        put(image, x - 1, y - 15, rgb("#20263A"))
        put(image, x + 1, y - 15, rgb("#20263A"))
        rect(image, x, y - 14, x + 3, y - 14, rgb("#E08A45"))
        return
    for ax, ay, side, k in ((52, 30, 1, 0.0), (43, 60, -1, 0.5)):
        x, y = iso.point(ax, ay, 1)
        graze = 1 if (p + k) % 1 < 0.6 else 0
        rect(image, x - 4, y - 6, x + 3, y - 3, rgb("#F1E4D8"))
        rect(image, x - 2, y - 6, x, y - 4, rgb("#8A5D4B"))
        rect(image, x + 2, y - 5, x + 3, y - 3, rgb("#8A5D4B"))
        for leg in (-4, -2, 1, 3):
            rect(image, x + leg, y - 2, x + leg, y, rgb("#C9B4A8"))
        head = x + (4 if side > 0 else -7)
        rect(image, head, y - 6 + 3 * graze, head + 2, y - 4 + 3 * graze, rgb("#8A5D4B"))
        put(image, head + (2 if side > 0 else 0), y - 4 + 3 * graze, rgb("#E3B7A8"))


SCENE = Scene(
    key="tiny-chalet",
    name="Tiny chalet",
    about="A piece of mountain on a tray: cows in summer, a snowman when it snows.",
    draw=draw,
    clock=ClockSpot(5, 6, rgb("#E9DFD0"), rgb("#20263A")),
    lantern=(40, 80),
)
