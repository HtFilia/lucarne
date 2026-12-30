"""Dusk Ridge: the house scene. A cabin by a mountain lake, in every weather."""

import math
import random

import numpy as np

from .canvas import (
    TAU,
    THRESHOLD,
    XX,
    YY,
    H,
    Picture,
    W,
    disc_mask,
    dithered,
    put,
    ramp,
    rect,
    rgb,
)
from .land import mirrored, mountain, pine, tree_line
from .scene import ClockSpot, Loop, Scene
from .sky import (
    Falling,
    Weather,
    clouds,
    fog,
    lightning,
    ripples,
    tone,
    tone_colour,
)

SHORE = 84
SKY = ramp("#2E2A47", "#3D3355", "#523E63", "#6D4C6F", "#8C5F7B", "#AD7885", "#CF9C96", "#EDC6A9")
STARS = [
    (9, 8, 0), (31, 15, 3), (47, 5, 1), (83, 11, 2), (97, 4, 0), (118, 17, 1),
    (133, 7, 3), (151, 13, 2), (72, 20, 1), (20, 27, 2), (144, 28, 0), (108, 29, 3),
]  # fmt: skip
STAR = ramp("#6E5C85", "#B7A3C4", "#FBEBDD")
FAR = ramp("#8A6581", "#9B7088", "#B4828F", "#775A7C", "#6C5276", "#F0CDB2", "#A07C98")
MID = ramp("#5E4A6C", "#7A5673", "#A8707C", "#4A3F62", "#413858", "#F6D9BC", "#7E6A92")
FAR_PEAKS = [
    ((18, 56), (0.9, 1.1), 7, 3),
    ((104, 52), (1.1, 1.0), 8, 5),
    ((142, 58), (1.0, 1.2), 6, 9),
]
MID_PEAKS = [
    ((62, 34), (0.95, 0.85), 15, 2),
    ((122, 62), (1.5, 1.3), 0, 4),
    ((6, 66), (1.4, 1.7), 0, 8),
]


def draw(weather: Weather) -> Loop:
    snowing = weather is Weather.SNOW
    clear = weather is Weather.CLEAR
    n = 48 if weather is Weather.STORM else 32

    def lit(code: str) -> tuple[int, int, int]:
        return tone_colour(rgb(code), weather)

    glow = np.hypot((XX - 62) * 0.9, (YY - 78) * 1.15)
    warmth = 2.3 if clear else 1.2
    field = YY / SHORE * 5.6 + warmth * np.clip(1 - glow / 72, 0, 1)
    sky = tone(dithered(field, SKY), weather)

    # Two planes of mountains, so that mist can pass between them.
    far = np.zeros((H, W, 3), np.uint8)
    far_mask = np.zeros((H, W), bool)
    mid, mid_mask = far.copy(), far_mask.copy()
    more_snow = 9 if snowing else 0
    for peak, slopes, snow, seed in FAR_PEAKS:
        mountain(far, far_mask, peak, SHORE, slopes, FAR, snow + more_snow, seed)
    for peak, slopes, snow, seed in MID_PEAKS:
        extra = more_snow + (4 if snowing and not snow else 0)
        mountain(mid, mid_mask, peak, SHORE, slopes, MID, snow + extra, seed)
    far, mid = tone(far, weather), tone(mid, weather)
    white = lit("#EDE3EE") if snowing else None
    tree_line(mid, mid_mask, 80, SHORE, lit("#332C46"), white)

    shades = {
        Weather.CLOUDS: ramp("#6F5F7F", "#927C95", "#C9A9AE"),
        Weather.RAIN: ramp("#3E3D55", "#4C4A64", "#63607A"),
        Weather.STORM: ramp("#292A3F", "#34344B", "#4A495F"),
        Weather.SNOW: ramp("#746F8A", "#8B859E", "#ABA4B8"),
    }
    haze = {
        Weather.CLOUDS: rgb("#A58FA6"),
        Weather.FOG: rgb("#B5A6B6"),
        Weather.RAIN: rgb("#62607A"),
        Weather.SNOW: rgb("#A9A3B8"),
        Weather.STORM: rgb("#46465E"),
    }
    falling = Falling(weather) if weather.wet or snowing else None
    drops = {
        Weather.RAIN: ramp("#5E607E", "#7C80A0", "#A6ACC8"),
        Weather.STORM: ramp("#4F5170", "#6C7092", "#989EBC"),
        Weather.SNOW: ramp("#B9B2C8", "#DAD4E2", "#FBF6F4"),
    }.get(weather, [])

    noise = random.Random(11)
    depth = H - SHORE - 1
    glints = []
    for _ in range(44 if clear else 20):
        y = SHORE + 2 + int(depth * noise.random() ** 1.2)
        size = noise.randint(2, 4 + (y - SHORE) // 6)
        glints.append((noise.gauss(62, 26), y, size, noise.random()))
    glint = [lit(code) for code in ("#A77A8A", "#D9A79B", "#F6D3B0")]

    frames = []
    for t in range(n):
        p = t / n
        flash = weather is Weather.STORM and t in (30, 31, 34)
        image = sky.copy()
        if weather in (Weather.CLEAR, Weather.CLOUDS):
            _stars(image, p, 1 if clear else 2)
        if clear and 20 <= t < 26:
            _shooting_star(image, t - 20)
        if weather in shades:
            deck = "few" if weather is Weather.CLOUDS else "deck"
            clouds(image, p, YY < SHORE, shades[weather], deck)
        if flash:
            image[:SHORE] = np.clip(image[:SHORE].astype(int) + 46, 0, 255)
            lightning(image, 128, 24, 66, rgb("#F4EEFA"), 5)
        image[far_mask] = far[far_mask]
        if weather in haze:
            strength = 1.3 if weather is Weather.FOG else 0.6
            fog(image, p, 50, 82, haze[weather], strength)
        image[mid_mask] = mid[mid_mask]
        if weather is Weather.FOG:
            fog(image, -p, 62, 90, haze[weather], 0.95)
        elif weather in haze:
            fog(image, -p, 74, 88, haze[weather], 0.5)

        # Water mirrors the picture above it, darker, with rows that sway.
        water = mirrored(image, SHORE, (0.70, 0.66, 0.82) if not snowing else (0.66, 0.68, 0.80))
        for y in range(SHORE + 1, H):
            near = (y - SHORE) / depth
            image[y] = np.roll(
                water[y], round(near * 2.4 * math.sin(TAU * (y / 9 - 2 * p))), axis=0
            )
        if weather.wet:
            ripples(image, p, SHORE, drops[1])
        else:
            for x, y, size, k in glints:
                wave = math.sin(TAU * (p + k))
                if wave > -0.2:
                    half = size * (0.5 + wave / 2)
                    centre = x + 2 * math.sin(TAU * (p + k * 3))
                    shade = glint[min(2, int((wave + 0.2) * 2.4))]
                    rect(image, centre - half, y, centre + half, y, shade)
        if weather is Weather.FOG:
            fog(image, p, 84, 108, haze[weather], 0.6)

        _headland(image, t, p, weather)
        if falling:
            falling.draw(image, p, drops, YY < 108)
        _foreground(image, weather)
        if falling:
            near = Falling(weather, seed=8, amount=0.18)
            near.draw(image, p, drops[1:] + drops[2:])
        frames.append(image)
    return Loop(frames, 120)


def _stars(image: Picture, p: float, dimmer: int) -> None:
    for x, y, k in STARS[::dimmer]:
        level = (math.sin(TAU * (2 * p + k / 4)) + 1) / 2
        put(image, x, y, STAR[min(3 - dimmer, int(level * 3))])
        if level > 0.93 and dimmer == 1:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                put(image, x + dx, y + dy, STAR[0])


def _shooting_star(image: Picture, step: int) -> None:
    head = step * 7
    for tail in range(9):
        put(image, 126 - head + tail, 9 + (head - tail) // 2, STAR[2 - min(2, tail // 3)])


def _headland(image: Picture, t: int, p: float, weather: Weather) -> None:
    """The point with the cabin, its smoke and its light on the water."""

    def lit(code: str) -> tuple[int, int, int]:
        return tone_colour(rgb(code), weather)

    snowing = weather is Weather.SNOW
    white, blue_white = lit("#EFE6F0"), lit("#B9AECB")
    dark = lit("#262338")
    for x in range(84, W):
        rise = (x - 84) / 76
        top = 98 - int(13 * math.sin(min(1, rise * 1.5) * 1.5)) + (x * 5) % 2
        foot = 98 + int(5 * min(1, rise * 2.2)) + (x // 3) % 2
        rect(image, x, top, x, foot, dark)
        if snowing:
            rect(image, x, top, x, foot - 2, blue_white)
            rect(image, x, top, x, min(foot - 2, top + 2 + (foot - top) // 3 + (x // 5) % 2), white)
        elif x % 4 == 0:
            put(image, x, top - 1, dark)
    rect(image, 121, 77, 138, 88, lit("#4A3640"))
    for y in range(78, 88, 3):
        rect(image, 121, y, 138, y, lit("#3A2B38"))
    for step in range(9):
        rect(
            image,
            119 + step,
            76 - step,
            140 - step,
            76 - step,
            white if snowing else lit("#2E2538"),
        )
    if snowing:
        rect(image, 119, 77, 140, 77, blue_white)
    for step in range(9):
        put(image, 119 + step, 76 - step, white if snowing else lit("#B4828F"))
    rect(image, 134, 65, 136, 72, lit("#3A2B38"))
    if snowing:
        rect(image, 134, 64, 136, 64, white)
    # Lamplight keeps its own colour whatever the weather.
    flame = ramp("#F2B66D", "#F8CE8C")[(t // 3 + t // 7) % 2]
    for left in (124, 131):
        rect(image, left, 80, left + 4, 84, flame)
        rect(image, left + 2, 80, left + 2, 84, rgb("#6B4538"))
        rect(image, left, 82, left + 4, 82, rgb("#6B4538"))
    for k in range(6):
        q = (p + k / 6) % 1
        x, y = 135 + 7 * q + 2.2 * math.sin(TAU * (q * 1.3)), 63 - 30 * q
        puff = disc_mask(x, y, 1.2 + 2.4 * q)
        image[puff & (q * 0.95 < THRESHOLD)] = lit("#A58CA6") if q < 0.45 else lit("#8C7394")
    for k in range(9):
        y = 106 + k * 2
        sway = round(1.6 * math.sin(TAU * (p * 2 + k / 4)))
        if (k + t // 4) % 5:
            rect(image, 124 + sway, y, 127 + sway - k // 4, y, rgb("#D9965F"))
            rect(image, 131 + sway, y, 134 + sway - k // 4, y, rgb("#D9965F"))
    load = white if snowing else None
    for x, foot, height in ((151, 92, 30), (143, 90, 21), (158, 95, 38), (109, 91, 15)):
        pine(image, x, foot, height, dark, lit("#5F4A6B"), -1, load)


def _foreground(image: Picture, weather: Weather) -> None:
    def lit(code: str) -> tuple[int, int, int]:
        return tone_colour(rgb(code), weather)

    snowing = weather is Weather.SNOW
    white = lit("#DCD0E2")
    front = lit("#1C1A2B")
    for x in range(58):
        top = 120 + int(8 * (x / 58) ** 1.5) - (x * 7) % 2
        rect(image, x, top, x, H - 1, white if snowing else front)
        if snowing:
            rect(image, x, top + 4 + x % 3, x, H - 1, lit("#C5BBD4"))
    for x, foot, height in ((8, 124, 62), (24, 125, 44), (37, 126, 27)):
        pine(image, x, foot, height, front, lit("#6D4C6F"), 1, white if snowing else None)


SCENE = Scene(
    key="dusk-ridge",
    name="Dusk Ridge",
    about="A lit cabin by a mountain lake, in the last light. Rain, snow, fog and storms reach it.",
    draw=draw,
    clock=ClockSpot(88, 9, rgb("#F6D9BC"), rgb("#2E2A47")),
    lantern=(114, 81),
)
