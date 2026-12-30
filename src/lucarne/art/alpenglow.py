"""Alpenglow: the first pink light on the peaks, and a red boat at its pier."""

import math
import random

import numpy as np

from .canvas import TAU, XX, YY, H, Picture, W, disc_mask, dithered, put, ramp, rect, rgb
from .land import mirrored, mountain, tree_line
from .scene import ClockSpot, Loop, Scene
from .sky import Air, Weather, ripples, tone

SHORE = 78
SKY = ramp("#8C90B8", "#A09CC0", "#B9A8C4", "#D3B3C2", "#E8BFBC", "#F5D0BA", "#FBE3C8")
FAR = ramp("#C79AA8", "#D9A5AB", "#E9B6B0", "#A48FB0", "#978AAE", "#FBE3D4", "#BFAAC4")
MID = ramp("#A8748C", "#D08A92", "#EFAE9E", "#77698F", "#6A6087", "#FFEBDD", "#A79BC0")
FAR_PEAKS = [
    ((14, 46), (1.0, 1.1), 12, 7),
    ((72, 50), (1.2, 1.2), 9, 4),
    ((150, 44), (1.1, 1.0), 13, 2),
]
MID_PEAKS = [
    ((104, 22), (0.75, 0.8), 24, 6),
    ((44, 48), (1.2, 1.0), 12, 3),
    ((160, 56), (1.3, 1.0), 6, 8),
]


def draw(weather: Weather) -> Loop:
    n = 48 if weather is Weather.STORM else 32
    air = Air(
        weather,
        n,
        clouds={
            Weather.CLOUDS: ramp("#B39DBB", "#D9B8C4", "#F9DCCB"),
            Weather.RAIN: ramp("#737391", "#8584A0", "#9E9CB4"),
            Weather.STORM: ramp("#4D4E6B", "#5C5D79", "#76768F"),
            Weather.SNOW: ramp("#A9A6BE", "#C0BBCE", "#DAD4E0"),
        }.get(weather),
        haze={
            Weather.CLOUDS: rgb("#DDC3CC"),
            Weather.FOG: rgb("#E2D3D8"),
            Weather.RAIN: rgb("#9A98AE"),
            Weather.SNOW: rgb("#D5CEDC"),
            Weather.STORM: rgb("#6E6E88"),
        }.get(weather),
    )
    snowing = weather is Weather.SNOW
    glow = np.hypot((XX - 104) * 0.8, (YY - 80) * 1.2)
    sky = tone(dithered(YY / SHORE * 4.6 + 1.6 * np.clip(1 - glow / 80, 0, 1), SKY), weather)
    far, far_mask = np.zeros((H, W, 3), np.uint8), np.zeros((H, W), bool)
    mid, mid_mask = far.copy(), far_mask.copy()
    for peak, slopes, snow, seed in FAR_PEAKS:
        mountain(far, far_mask, peak, SHORE, slopes, FAR, snow + 8 * snowing, seed)
    for peak, slopes, snow, seed in MID_PEAKS:
        mountain(mid, mid_mask, peak, SHORE, slopes, MID, snow + 10 * snowing, seed)
    far, mid = tone(far, weather), tone(mid, weather)
    white = air.light("#F4EAF0") if snowing else None
    tree_line(mid, mid_mask, 74, SHORE, air.light("#5C5478"), white)

    noise = random.Random(5)
    glints = [
        (noise.gauss(104, 30), SHORE + 3 + int(44 * noise.random() ** 1.3), noise.random())
        for _ in range(26)
    ]
    frames = []
    for t in range(n):
        p = t / n
        image = sky.copy()
        air.behind(image, t, p, SHORE, 60)
        image[far_mask] = far[far_mask]
        air.between(image, p, 44, 78, 0.6, 1.2)
        image[mid_mask] = mid[mid_mask]
        air.between(image, -p, 62, 84, 0.5, 1.0)
        if weather is Weather.CLEAR:  # morning mist, thin, on the water only
            Air(Weather.FOG, n, haze=rgb("#F3DCD3")).between(image, p, 71, 81, 0.5, 0.55)

        water = mirrored(image, SHORE, (0.86, 0.84, 0.93), 1.5)
        for y in range(SHORE + 1, H):
            sway = (y - SHORE) / 50 * 2.2 * math.sin(TAU * (y / 10 - 2 * p))
            image[y] = np.roll(water[y], round(sway), axis=0)
        if weather.wet:
            ripples(image, p, SHORE, air.drops[2])
        else:
            for x, y, k in glints:
                wave = math.sin(TAU * (p + k))
                if wave > 0:
                    half = (1 + (y - SHORE) / 14) * wave
                    rect(image, x - half, y, x + half, y, air.light("#FFEBDD"))
        air.fall(image, p, 100)
        _birds(image, p, weather)
        _pier(image, air, p, snowing)
        air.in_front(image, p)
        frames.append(image)
    return Loop(frames, 120)


def _birds(image: Picture, p: float, weather: Weather) -> None:
    if weather.wet or weather is Weather.FOG:
        return
    for k, (x, y) in enumerate(((40, 26), (47, 30), (53, 24))):
        bx, by = x + 2 * math.sin(TAU * p), y + math.sin(TAU * (p + k / 5))
        up = (p * 4 + k / 3) % 1 < 0.5
        for side in (-1, 1):
            put(image, bx + side, by, rgb("#5C5478"))
            put(image, bx + 2 * side, by + (-1 if up else 1), rgb("#5C5478"))


def _pier(image: Picture, air: Air, p: float, snowing: bool) -> None:
    wood, light, dark = air.light("#8A6470"), air.light("#C79A94"), air.light("#4A3C58")
    top = air.light("#F6EEF4") if snowing else light
    for x in (14, 36, 58):  # piles, with their reflections
        rect(image, x, 104, x + 2, 118, dark)
        for y in range(119, 126, 2):
            sway = round(1.2 * math.sin(TAU * (p * 2 + y / 7)))
            rect(image, x + sway, y, x + 2 + sway, y, dark)
    rect(image, 0, 101, 64, 104, wood)
    rect(image, 0, 101, 64, 101 + snowing, top)
    for x in range(4, 64, 6):
        rect(image, x, 102 + snowing, x, 104, dark)
    # The boat, on its rope.
    bob = round(0.9 * math.sin(TAU * p))
    x, y = 84, 106 + bob
    hull = disc_mask(x + 16, y - 3, 19, 11) & (y <= YY) & (y + 7 >= YY)
    image[hull] = air.light("#B2545C")
    image[hull & (y + 4 < YY)] = air.light("#8A4152")
    rect(image, x - 2, y - 1, x + 34, y, air.light("#F0C9B0"))
    rect(image, x + 4, y - 1, x + 28, y - 1, air.light("#6B4458"))
    rect(image, x + 13, y - 2, x + 18, y - 1, top)
    for step in range(20):
        q = step / 19
        put(image, 64 + q * 18, 103 + 5 * math.sin(math.pi * q) + q * (bob + 2), dark)
    for row in range(5):
        sway = round(1.4 * math.sin(TAU * (p * 2 + row / 4)))
        half = 15 - row * 2
        left = x + 16 - half + sway
        rect(image, left, y + 9 + row * 2, left + 2 * half, y + 9 + row * 2, air.light("#9C5566"))
    # Reeds, closer than everything.
    for k in range(9):
        rx, height = 132 + k * 3 + (k * k) % 3, 16 + (k * 7) % 13
        for step in range(height):
            q = step / height
            lean = 2.4 * q * q * math.sin(TAU * (p + k / 9)) + q * (k % 3 - 1) * 2
            put(image, rx + lean, H - 1 - step, dark)
        if k % 2:
            lean = 2.4 * math.sin(TAU * (p + k / 9)) + (k % 3 - 1) * 2
            tip = H - 1 - height
            rect(image, rx + lean, tip - 3, rx + lean + 1, tip + 1, air.light("#7B5560"))


SCENE = Scene(
    key="alpenglow",
    name="Alpenglow",
    about="First light on the peaks, a red boat at its pier, mist on the lake.",
    draw=draw,
    clock=ClockSpot(6, 8, rgb("#FFF3E6"), rgb("#7F7AA4")),
    lantern=(6, 93),
)
