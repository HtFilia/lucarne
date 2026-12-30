"""Lighthouse: the beam sweeps over the swell, the keeper's window is lit."""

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
    triangle_wave,
)
from .scene import ClockSpot, Loop, Scene
from .sky import Air, Weather, tone

HORIZON = 80
SKY = ramp("#26304F", "#36406A", "#51507F", "#75628F", "#A17893", "#CF9690", "#F0BE9A")
SEA = ramp("#5F6A8C", "#475A7E", "#354A6E", "#283A5C", "#1E2C49")
LAMP = (118, 31)


def draw(weather: Weather) -> Loop:
    n = 60
    air = Air(weather, n)
    glow = np.hypot((XX - 34) * 0.8, (YY - HORIZON) * 1.4)
    sky = tone(dithered(YY / HORIZON * 4.6 + 2.0 * np.clip(1 - glow / 74, 0, 1), SKY), weather)
    sea = tone(dithered((YY - HORIZON) / (H - HORIZON) * 4.6, SEA), weather)
    rough = {Weather.STORM: 2.2, Weather.RAIN: 1.4}.get(weather, 1.0)
    noise = random.Random(12)
    crests = [
        (noise.uniform(0, W), HORIZON + 2 + int(46 * noise.random() ** 1.5), noise.random())
        for _ in range(int(80 * rough))
    ]
    foam, crest = air.light("#DCE3EC"), air.light("#8F9DBA")
    sun = [air.light(code) for code in ("#D59A8E", "#F6CDA4")]
    frames = []
    for t in range(n):
        p = t / n
        image = sky.copy()
        if weather is Weather.CLEAR:
            for x, y in ((12, 9), (52, 14), (70, 5), (86, 22), (148, 10), (138, 26), (30, 24)):
                if (p * 2 + x / 9) % 1 < 0.8:
                    put(image, x, y, rgb("#C8C6DC"))
        air.behind(image, t, p, HORIZON, 60)
        air.between(image, p, 58, 88, 0.6, 1.1)
        image[HORIZON:] = sea[HORIZON:]
        for x, y, k in crests:
            near = (y - HORIZON) / 48
            wave = math.sin(TAU * (p * 2 + k))
            if wave < -0.1:
                continue
            half = (1 + 5 * near) * (0.5 + wave / 2) * (0.8 + rough * 0.3)
            cx = (x + 5 * near * math.sin(TAU * (p + k))) % W
            lit = abs(cx - 34) < 9 + 12 * near and not weather.wet
            shade = sun[wave > 0.5] if lit else (foam if wave > 0.9 / rough**0.3 else crest)
            rect(image, cx - half, y, cx + half, y, shade)
        _beam(image, p, weather)
        air.between(image, -p, 70, 100, 0, 0.7)
        _rock(image, air, p, foam, rough)
        _tower(image, air, p)
        air.fall(image, p)
        air.in_front(image, p)
        frames.append(image)
    return Loop(frames, 100)


def _beam(image: Picture, p: float, weather: Weather) -> None:
    """Two opposite beams on a turning lamp: long from the side, short in front."""
    x, y = LAMP
    thick = {Weather.FOG: 1.5, Weather.RAIN: 1.25, Weather.STORM: 1.25}.get(weather, 1.0)
    for turn in (0.0, 0.5):
        angle = TAU * (p + turn)
        reach = 170 * math.cos(angle)
        facing = math.sin(angle)
        if abs(reach) < 12:
            continue
        spread = 13 * thick * (0.35 + abs(math.cos(angle)))
        drop = 9 * facing
        mask = polygon_mask(
            [(x, y), (x + reach, y + drop - spread), (x + reach, y + drop + spread)]
        )
        distance = np.abs(XX - x) / 160
        edge = np.clip(
            1.6
            * (
                1
                - np.abs(YY - y - drop * np.abs(XX - x) / abs(reach))
                / np.maximum(1, spread * np.abs(XX - x) / abs(reach))
            ),
            0,
            1,
        )
        strength = np.clip((0.62 if facing > -0.3 else 0.42) - 0.46 * distance, 0, 1) * edge * thick
        level = np.floor(strength * 5)
        level += (strength * 5 - level - 0.5) * 2 + 0.5 > THRESHOLD
        share = np.where(mask, np.minimum(level / 5, 0.7), 0)[..., None]
        image[:] = np.round(image * (1 - share) + np.array((255, 232, 184)) * share).astype(
            np.uint8
        )


def _rock(image: Picture, air: Air, p: float, foam: tuple[int, int, int], rough: float) -> None:
    top = 74 + 3 * triangle_wave(XX / 19) + 1.5 * triangle_wave(XX / 7)
    left = 86 - (YY - 78) * 0.55 + 2.5 * triangle_wave(YY / 9)
    rock = (top + np.clip(104 - XX, 0, 40) * 0.55 <= YY) & (left <= XX) & (YY <= 116)
    # Facets: cells around scattered points, lighter towards the sunset.
    noise = random.Random(31)
    cells = [(noise.uniform(60, W + 6), noise.uniform(74, 118), noise.random()) for _ in range(46)]
    gaps = np.stack([np.abs(XX - cx) * 0.8 + np.abs(YY - cy) * 1.5 for cx, cy, _ in cells])
    nearest = np.argmin(gaps, axis=0)
    tones = [air.light(code) for code in ("#23263C", "#2D3149", "#3B3F5A", "#525370", "#7D6678")]
    for index, (cx, _, k) in enumerate(cells):
        tone_index = min(4, max(0, int(k * 2.6 + (112 - cx) / 17)))
        image[rock & (nearest == index)] = tones[tone_index]
    crack = rock & (nearest != np.roll(nearest, 1, axis=0)) & (nearest % 3 > 0)
    image[crack] = tones[0]
    crown = rock & ~np.roll(rock, 1, axis=0)
    image[crown] = air.light("#F4EEF4") if air.weather is Weather.SNOW else air.light("#6F7A6C")
    if air.weather is Weather.SNOW:
        image[np.roll(crown, 1, axis=0) & rock] = air.light("#CFC9DA")
    else:
        image[np.roll(crown, 1, axis=0) & rock] = air.light("#4F5A56")
    for x in range(62, W):  # surf, breathing at the foot of the rock
        swell = math.sin(TAU * (p * 2 + x / 31)) + 0.6 * math.sin(TAU * (p * 3 - x / 17))
        y = 115 + round(1.3 * swell)
        if x > 66 + 2 * swell:
            rect(image, x, y, x, y + 1 + (swell > 0.6), foam)
            rect(image, x, y + 3, x, H - 1, air.light("#1E2C49"))
            if (x * 7 + int(p * 60) // 6) % 11 == 0:
                put(image, x, y + 5 + x % 5, air.light("#8F9DBA"))
        burst = math.sin(TAU * (p * 2 + x / 31))
        if burst > 0.82 and 64 < x < 96:
            put(image, x, y - 2 - (x * 5) % int(3 + 4 * rough), foam)


def _tower(image: Picture, air: Air, p: float) -> None:
    x, y = LAMP
    stone, shade, red, red_shade = (
        air.light(code) for code in ("#EFE1D6", "#B7A6B4", "#C0575A", "#8C4354")
    )
    for row in range(40, 82):
        half = 5.2 + (row - 40) * 0.075
        banded = (row - 40) // 9 % 2 == 1
        rect(image, x - half, row, x + half, row, red if banded else stone)
        rect(image, x + half * 0.25, row, x + half, row, red_shade if banded else shade)
    for window in (51, 67):
        rect(image, x - 2, window, x - 1, window + 3, rgb("#F8CE8C"))
    rect(image, x - 8, 38, x + 8, 39, air.light("#2B2F47"))
    for post in range(-8, 9, 4):
        rect(image, x + post, 35, x + post, 37, air.light("#2B2F47"))
    rect(image, x - 8, 35, x + 8, 35, air.light("#2B2F47"))
    front = max(0.0, math.sin(TAU * p) ** 2)
    rect(image, x - 4, 26, x + 4, 36, rgb("#F2B66D"))
    rect(image, x - 3, 27, x + 3, 35, rgb("#FCE8BC"))
    if front > 0.75:  # it looks straight at you
        image[disc_mask(x, y, 7, 7) & (THRESHOLD > 0.45)] = rgb("#FFF6DA")
        rect(image, x - 4, 27, x + 4, 35, rgb("#FFFFFF"))
    rect(image, x - 5, 25, x + 5, 25, air.light("#8C4354"))
    for step in range(5):
        rect(image, x - 5 + step, 24 - step, x + 5 - step, 24 - step, red)
    rect(image, x, 16, x, 19, air.light("#2B2F47"))
    # The keeper's house.
    rect(image, 130, 66, 149, 79, stone)
    rect(image, 143, 66, 149, 79, shade)
    snow = air.weather is Weather.SNOW
    for step in range(7):
        code = "#F4EEF4" if snow else "#8C4354"
        rect(image, 128 + step, 65 - step, 151 - step, 65 - step, air.light(code))
    rect(image, 134, 70, 138, 74, rgb("#F8CE8C"))
    rect(image, 136, 70, 136, 74, air.light("#8C4354"))


SCENE = Scene(
    key="lighthouse",
    name="Lighthouse",
    about="The beam sweeps the swell once per loop. Fog and rain make it thicker.",
    draw=draw,
    clock=ClockSpot(7, 8, rgb("#F8DCC0"), rgb("#26304F")),
    lantern=(141, 82),
)
