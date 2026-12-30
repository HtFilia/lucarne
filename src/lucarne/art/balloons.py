"""Balloons: a quiet morning flight over rolling hills."""

import math
import random

import numpy as np

from .canvas import (
    TAU,
    XX,
    YY,
    Colour,
    H,
    Mask,
    Picture,
    W,
    disc_mask,
    dithered,
    edge,
    paint,
    polygon_mask,
    put,
    ramp,
    rect,
    rgb,
)
from .scene import ClockSpot, Loop, Scene
from .sky import Air, Weather, tone

SKY = ramp("#9DB4D3", "#B4C4DA", "#CDD0DC", "#E6D6D4", "#F6DEC6", "#FBE8CC")
HILLS = [
    # top, height of the waves, their length, phase, colours (lit, body, shade)
    (74, 5, 83, 0.1, ("#B9BFD2", "#A9B1C8", "#9AA4BE")),
    (84, 6, 61, 0.55, ("#A8C0AE", "#94AF9F", "#7F9C91")),
    (95, 5, 97, 0.3, ("#C3CE9A", "#A9BA84", "#8FA474")),
    (109, 6, 121, 0.75, ("#D9CC8C", "#BDB878", "#9AA067")),
]
STRIPES = [
    ("#D9705F", "#F3E2CA", "#B2545C"),
    ("#7A8FBF", "#F3E2CA", "#5F709F"),
    ("#E3AE57", "#C96F45", "#B9853F"),
    ("#86A585", "#F3E2CA", "#67866C"),
    ("#A98BB8", "#EBC9C4", "#856A98"),
]
# x, y, radius, stripes, phase. The last ones are far away.
FLYING = [
    (46, 44, 19, 0, 0.0),
    (118, 58, 13, 1, 0.35),
    (84, 30, 8, 2, 0.6),
    (144, 34, 6, 3, 0.15),
    (18, 70, 5, 4, 0.8),
]


def draw(weather: Weather) -> Loop:
    n = 48
    air = Air(
        weather,
        n,
        clouds={
            Weather.CLOUDS: ramp("#B5B9CC", "#D3D2DC", "#F6EDE4"),
            Weather.RAIN: ramp("#737B94", "#868DA3", "#A0A5B7"),
            Weather.STORM: ramp("#4F566D", "#5F667C", "#7A8094"),
            Weather.SNOW: ramp("#AAAEC2", "#C2C4D3", "#DDDCE5"),
        }.get(weather),
        haze={
            Weather.CLOUDS: rgb("#D3D2DC"),
            Weather.FOG: rgb("#E1DDE0"),
            Weather.RAIN: rgb("#9BA0B2"),
            Weather.SNOW: rgb("#D5D5DF"),
            Weather.STORM: rgb("#70768A"),
        }.get(weather),
    )
    sun = np.hypot((XX - 128) * 0.9, (YY - 76) * 1.1)
    sky = tone(dithered(YY / 80 * 4.4 + 1.5 * np.clip(1 - sun / 60, 0, 1), SKY), weather)
    if weather is Weather.CLEAR:
        paint(sky, disc_mask(128, 70, 8), rgb("#FFF6DE"))
    hills = [_hill(air, index) for index in range(len(HILLS))]
    grounded = weather.wet
    frames = []
    for t in range(n):
        p = t / n
        image = sky.copy()
        air.behind(image, t, p, 74, 60)
        if weather is Weather.CLEAR:
            _wisps(image, p)
        for index, (land, mask) in enumerate(hills):
            image[mask] = land[mask]
            air.between(image, p if index % 2 else -p, 66 + 11 * index, 92 + 11 * index, 0.35, 0.8)
            if index == 1 and not grounded:
                for spot in FLYING[2:]:
                    _balloon(image, air, spot, p)
        if grounded:  # nobody flies in this: they wait on the grass
            for spot in ((40, 101, 12, 0, 0.0), (70, 97, 9, 1, 0.3), (122, 99, 10, 3, 0.6)):
                _balloon(image, air, spot, p, tied=True)
        else:
            for spot in FLYING[1::-1]:
                _balloon(image, air, spot, p)
        air.fall(image, p)
        air.in_front(image, p)
        frames.append(image)
    return Loop(frames, 120)


def _wisps(image: Picture, p: float) -> None:
    for x, y, half in ((66, 13, 9), (112, 9, 15), (148, 46, 9), (72, 60, 8)):
        cx = x + 2.5 * math.sin(TAU * (p + x / 50))
        rect(image, cx - half, y, cx + half, y, rgb("#F3E6E0"))
        rect(image, cx - half * 0.5, y - 1, cx + half * 0.7, y - 1, rgb("#FBF3EC"))
        rect(image, cx - half * 0.7, y + 1, cx + half * 0.3, y + 1, rgb("#E3DDE2"))


def _hill(air: Air, index: int) -> tuple[Picture, Mask]:
    top, height, length, phase, codes = HILLS[index]
    snowing = air.weather is Weather.SNOW
    if snowing:
        codes = ("#F6F4F8", "#E3E3EE", "#C9CBDC") if index else ("#D9DBE8", "#CBCEDF", "#BBC0D4")
    tones = [air.light(code) for code in codes]
    image, mask = np.zeros((H, W, 3), np.uint8), np.zeros((H, W), bool)
    noise = random.Random(index + 40)
    crests = [
        round(top + height * math.sin(TAU * (x / length + phase)) + 1.4 * math.sin(x / 9 + index))
        for x in range(W)
    ]
    slopes = np.array([crests[min(W - 1, x + 3)] - crests[max(0, x - 3)] for x in range(W)])
    crest = np.array(crests)
    mask = crest <= YY
    depth = (YY - crest) / 22 + slopes / 7
    image[:] = dithered(np.clip(depth, 0, 2.4), tones)
    image[crest == YY] = tones[0]
    if index >= 2:  # fields, hedges and small trees
        lines = (XX * 0.5 + (YY - crest) * 2.4 + index * 9) % 26 < 1.2
        image[lines & mask & (crest + 2 < YY)] = tones[2]
    for _ in range(16 if index else 0):
        x = noise.randint(2, W - 3)
        y = crests[x] + noise.randint(0, 5 + 3 * index)
        size = 1.0 + index * 0.75
        crown = disc_mask(x, y - size, size, size * 1.15)
        leaf, light = ("#6F8A72", "#98B08C") if noise.random() < 0.6 else ("#B98A54", "#DDB477")
        paint(image, crown, air.light(leaf))
        top_light = disc_mask(x - 0.8, y - size - 0.8, size * 0.6)
        paint(image, crown & top_light, air.light("#F6F4F8" if snowing else light))
        mask |= crown
    return image, mask


def _balloon(
    image: Picture,
    air: Air,
    spot: tuple[int, int, int, int, float],
    p: float,
    tied: bool = False,
) -> None:
    x, y, r, stripes, phase = spot
    if not tied:
        x = x + round(1.6 * math.sin(TAU * (p + phase)))
        y = y + round(max(1, r / 6) * math.sin(TAU * (p + phase + 0.2)))
    else:
        x = x + round(math.sin(TAU * (2 * p + phase)))
    main, second, shade = (air.light(code) for code in STRIPES[stripes])
    envelope = disc_mask(x, y, r, r) & (y + r * 0.35 >= YY)
    skirt = polygon_mask([(x - r * 0.94, y + r * 0.33), (x + r * 0.94, y + r * 0.33),
                          (x + r * 0.28, y + r * 1.25), (x - r * 0.28, y + r * 1.25)])  # fmt: skip
    body = envelope | skirt
    # Gores: stripes that narrow towards the edge, as on a sphere.
    width = np.where(y + r * 0.35 < YY, 0.94 - 0.72 * (YY - y - r * 0.33) / (r * 0.92), 0.0)
    round_width = np.sqrt(np.clip(1 - ((YY - y) / r) ** 2, 0.02, 1))
    q = (XX - x) / (r * np.where(y + r * 0.35 < YY, np.maximum(width, 0.2), round_width))
    gore = np.floor((np.arcsin(np.clip(q, -1, 1)) / math.pi + 0.5) * (7 if r > 9 else 5)).astype(
        int
    )
    paint(image, body, main)
    paint(image, body & (gore % 2 == 1), second)
    dark = body & (q > 0.5)
    image[dark] = (image[dark] * 0.86).astype(np.uint8)
    paint(image, body & edge(body, 1, 0), shade)
    if r > 9:
        band = body & (np.abs(YY - y - r * 0.18) < r * 0.08)
        paint(image, band, shade)
        paint(
            image, body & disc_mask(x - r * 0.45, y - r * 0.5, r * 0.18, r * 0.12), rgb("#FFF8EC")
        )
    basket = y + r * 1.25 + max(2, r * 0.28)
    half = max(1, round(r * 0.17))
    burning = not tied and (p * 2 + phase) % 1 < 0.22
    if burning and r > 7:
        rect(image, x - 1, y + r * 1.25, x, y + r * 1.25 + 2, rgb("#FFDF8E"))
    rope: Colour = air.light("#6B5A5C")
    for step in range(int(basket - y - r * 1.25) + 1):
        put(image, x - half, y + r * 1.25 + step, rope)
        put(image, x + half, y + r * 1.25 + step, rope)
    rect(image, x - half, basket, x + half, basket + max(1, r * 0.2), air.light("#8E6448"))
    rect(image, x - half, basket, x + half, basket, air.light("#C9976B"))


SCENE = Scene(
    key="balloons",
    name="Balloons",
    about="Hot-air balloons on a calm morning. In rain and storms they wait on the grass.",
    draw=draw,
    clock=ClockSpot(6, 6, rgb("#FFFFFF"), rgb("#7F92B5")),
    lantern=(148, 113),
)
