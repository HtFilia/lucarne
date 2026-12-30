"""Night pass: a tent under the Milky Way, and a fire that keeps going."""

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
    polygon_mask,
    put,
    ramp,
    rect,
    rgb,
)
from .land import mountain, pine
from .scene import ClockSpot, Loop, Scene
from .sky import Air, Weather, tone

SKY = ramp("#10132A", "#161B38", "#1F2748", "#2B3558", "#3C4468", "#555578")
FAR = ramp("#2F3757", "#3A4366", "#4A5478", "#262D4B", "#212744", "#B8C2DC", "#6C7699")
NEAR = ramp("#1E2440", "#262D4C", "#323A5C", "#191E37", "#151A30", "#9AA6C6", "#525C80")
GROUND = 96


def draw(weather: Weather) -> Loop:
    n = 48 if weather is Weather.STORM else 40
    air = Air(
        weather,
        n,
        clouds={
            Weather.CLOUDS: ramp("#232A48", "#2F3757", "#465072"),
            Weather.RAIN: ramp("#1E2338", "#282E46", "#3A4159"),
            Weather.STORM: ramp("#171B2D", "#20253A", "#30364C"),
            Weather.SNOW: ramp("#363C56", "#454B66", "#5E647E"),
        }.get(weather),
        haze={
            Weather.CLOUDS: rgb("#3C4468"),
            Weather.FOG: rgb("#6A6F8C"),
            Weather.RAIN: rgb("#363C56"),
            Weather.SNOW: rgb("#6E7490"),
            Weather.STORM: rgb("#2A3048"),
        }.get(weather),
    )
    snowing = weather is Weather.SNOW
    starry = weather in (Weather.CLEAR, Weather.CLOUDS)
    sky = dithered(YY / GROUND * 4.9, SKY)
    noise = random.Random(17)
    stars = []
    if starry:
        # The Milky Way: a band of three tones, torn by dark dust.
        along = (XX - 20) * 0.80 + YY * 0.60
        across = (XX - 104) * 0.60 - (YY - 30) * 0.80
        dust = 3.2 * np.sin(along / 7) + 2.1 * np.sin(along / 3.1 + 1)
        band = np.clip(1 - np.abs(across + dust) / 17, 0, 1)
        rift = np.abs(across + 2.4 * np.sin(along / 9)) < 1.9
        sky[(band * 0.95 > THRESHOLD) & ~rift] = rgb("#2F3560")
        sky[(band * 0.62 - 0.12 > THRESHOLD) & ~rift] = rgb("#4A4B7C")
        sky[(band * 0.42 - 0.16 > THRESHOLD) & ~rift] = rgb("#7C73A2")
        for _ in range(150):
            x, y = noise.randint(0, W - 1), noise.randint(0, 80)
            near_band = band[y, x] > noise.random() * 0.9
            if near_band or noise.random() < 0.35:
                stars.append((x, y, noise.random(), noise.random()))
    sky = tone(sky, weather)
    land, covered = np.zeros((H, W, 3), np.uint8), np.zeros((H, W), bool)
    for peak, slopes, snow, seed in (((30, 58), (1.2, 1.0), 9, 3), ((92, 48), (1.0, 0.9), 13, 6),
                                     ((146, 60), (1.1, 1.2), 7, 9)):  # fmt: skip
        mountain(land, covered, peak, GROUND, slopes, FAR, snow + 8 * snowing, seed)
    front, front_covered = land.copy(), np.zeros((H, W), bool)
    for peak, slopes, seed in (((4, 70), (1.0, 1.6), 5), ((124, 74), (2.0, 2.2), 8)):
        mountain(front, front_covered, peak, GROUND, slopes, NEAR, 6 * snowing, seed)
    land, front = tone(land, weather), tone(front, weather)

    fire = (104, 108)
    warmth = np.clip(1 - np.hypot(XX - fire[0], (YY - fire[1] - 2) * 2.1) / 58, 0, 1)
    if snowing:
        meadow = ramp("#6C7694", "#8D93AC", "#B39A98", "#DDB08C", "#F3CE9C")
    else:
        meadow = ramp("#171C2E", "#232A3A", "#3E3A3C", "#6E5140", "#A87448")
    frames = []
    for t in range(n):
        p = t / n
        flicker = 0.10 * math.sin(TAU * 5 * p) + 0.07 * math.sin(TAU * (8 * p + 0.3))
        image = sky.copy()
        for x, y, k, size in stars:
            level = (math.sin(TAU * (p * (1 + int(k * 3)) + k)) + 1) / 2
            tones = ramp("#59608C", "#9BA3C8", "#E9ECF8")
            put(image, x, y, tones[min(2, int(level * 2 + size * 1.2))])
            if size > 0.965:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    put(image, x + dx, y + dy, tones[int(level * 1.6)])
        air.behind(image, t, p, 88, 36)
        image[covered] = land[covered]
        air.between(image, p, 56, 98, 0.7, 1.1)
        image[front_covered] = front[front_covered]
        air.between(image, -p, 78, 104, 0.4, 0.9)
        ground = dithered(0.3 + (3.6 + 2.2 * flicker) * warmth**1.3, meadow)
        crest = GROUND + np.round(1.5 * np.sin(XX / 17) + np.sin(XX / 6)).astype(int)
        image[crest <= YY] = ground[crest <= YY]
        load = air.light("#C6CCDD") if snowing else None
        for x, foot, height in ((12, 104, 44), (27, 107, 30), (150, 103, 36), (138, 100, 22)):
            pine(image, x, foot, height, rgb("#0E1120"), rgb("#4A3A3C"), 1 if x < 90 else -1, load)
        _tent(image, flicker, snowing)
        _campfire(image, t, p, fire, weather)
        air.fall(image, p)
        air.in_front(image, p)
        frames.append(image)
    return Loop(frames, 100)


def _tent(image: Picture, flicker: float, snowing: bool) -> None:
    """Lit from inside: the lamp in it stays steady, the fire outside doesn't."""
    left = polygon_mask([(44, 112), (62, 84), (74, 114)]) & (YY <= 112)
    right = polygon_mask([(62, 84), (74, 114), (88, 108)]) & (YY <= 113)
    glow = np.hypot(XX - 64, YY - 106) / 26
    image[left] = dithered(3.4 * np.clip(1 - glow, 0, 1) + 0.5, ramp(
        "#9A4F3E", "#C96F45", "#EE9E52", "#FBCB7C"))[left]  # fmt: skip
    image[right] = rgb("#8A4640") if flicker < 0.05 else rgb("#9A4F3E")
    door = polygon_mask([(56, 113), (62, 92), (67, 114)]) & (YY <= 111)
    image[door] = rgb("#FBCB7C")
    image[polygon_mask([(58, 113), (62, 98), (65, 114)]) & (YY <= 111)] = rgb("#FFE9B4")
    rect(image, 61, 107, 63, 111, rgb("#C96F45"))  # somebody reads in there
    rect(image, 61, 105, 63, 107, rgb("#A85A40"))
    for step in range(28):  # ridge and guy ropes
        q = step / 27
        put(image, 62 + q * 12, 84 + q * 30, rgb("#5E3238"))
    for step in range(12):
        put(image, 44 - step * 0.8, 112 + step * 0.35, rgb("#59505A"))
        put(image, 88 + step * 0.7, 108 + step * 0.4, rgb("#59505A"))
    if snowing:
        for step in range(9):
            rect(image, 62 - step * 0.62, 84 + step, 62 + step * 0.9, 84 + step, rgb("#DDE1EC"))


def _campfire(image: Picture, t: int, p: float, spot: tuple[int, int], weather: Weather) -> None:
    x, y = spot
    for dx in (-8, -5, 5, 8):
        image[disc_mask(x + dx, y + 3, 2.2, 1.6)] = rgb("#4E4852")
    rect(image, x - 6, y + 2, x + 6, y + 3, rgb("#5A3A30"))
    rect(image, x - 4, y + 1, x + 7, y + 1, rgb("#7A4E3A"))
    strength = 0.65 if weather.wet else 1.0
    layers = (
        ("#C9502F", 5.4, 14),
        ("#F0873C", 4.0, 10),
        ("#FBC765", 2.5, 6.5),
        ("#FFF0BE", 1.2, 3.4),
    )
    for code, half, height in layers:
        height *= strength
        for column in range(-6, 7):
            reach = 1 - (abs(column) / half) ** 1.6
            if reach <= 0:
                continue
            lick = 0.72 + 0.28 * math.sin(TAU * (3 * p + column * 0.23)) * math.cos(
                TAU * (5 * p + column * 0.41)
            )
            rect(image, x + column, y + 1 - height * reach * lick, x + column, y + 1, rgb(code))
    for k in range(7):  # sparks
        q = (p * 2 + k / 7) % 1
        sx = x + 5 * math.sin(TAU * (k * 0.37 + q * 0.6)) * (0.3 + q)
        if q < 0.85 * strength:
            put(image, sx, y - 10 - 26 * q, rgb("#FBC765") if q < 0.45 else rgb("#C9502F"))


SCENE = Scene(
    key="night-pass",
    name="Night pass",
    about="A tent and a campfire under the Milky Way. Stars twinkle, sparks climb.",
    draw=draw,
    clock=ClockSpot(7, 8, rgb("#F3CE9C"), rgb("#10132A")),
    lantern=(90, 100),
)
