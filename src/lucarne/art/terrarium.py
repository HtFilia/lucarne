"""Terrarium: moss, mushrooms and a snail in the morning sun."""

import math
import random

import numpy as np

from .canvas import (
    TAU,
    THRESHOLD,
    XX,
    YY,
    H,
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
    triangle_wave,
)
from .scene import ClockSpot, Loop, Scene
from .sky import Weather


def draw(weather: Weather) -> Loop:
    n = 32
    wall = ramp("#D9BFB4", "#E3CDC2", "#EDDCD0", "#F6EADD")
    beam = np.clip(1 - np.abs((XX - 40) - (YY - 10) * 0.75) / 46, 0, 1)
    still = dithered(0.4 + 2.5 * beam, wall)
    for x in (14, 40, 66):  # window light on the wall
        paint(
            still,
            polygon_mask([(x, 0), (x + 20, 0), (x + 62, 60), (x + 42, 60)]) & (THRESHOLD > 0.55),
            wall[3],
        )
    rect(still, 0, 108, W - 1, H - 1, rgb("#B98363"))
    rect(still, 0, 108, W - 1, 109, rgb("#E2B48E"))
    rect(still, 0, 110, W - 1, 110, rgb("#CC9873"))
    for y in (114, 119, 124):
        for x in range(W):
            if (x // 17 + y) % 4:
                put(still, x, y, rgb("#A67254"))

    cx, left, right, top, base = 80, 42, 118, 22, 106
    jar = np.zeros((H, W), bool)
    for y in range(top, base + 1):
        neck = max(0, 1 - (y - top) / 13)
        foot = max(0, 1 - (base - y) / 8)
        inset = 14 * neck**2 + 7 * foot**2.4
        jar[y, int(left + inset) : int(right - inset) + 1] = True
    soil = jar & (84 + 2 * triangle_wave(XX / 37) + triangle_wave(XX / 11) < YY)
    drain = jar & (YY > 98)
    noise = random.Random(5)
    specks = np.random.default_rng(5).random((H, W))
    greens = ramp("#3F6350", "#578065", "#7BA37D", "#A9C894", "#D3E2AE")

    def moss(image, x, y, rx, ry):
        mound = disc_mask(x, y, rx, ry) & jar & (y + 3 > YY)
        light = ((x - XX) / rx * 0.6 + (y - YY) / ry * 1.5 + 0.4) * 1.9
        shade = dithered(light, greens[:4], sharp=1.2)
        image[mound] = shade[mound]
        for px in range(int(x - rx), int(x + rx), 3):
            ys = np.where(mound[:, max(0, min(W - 1, px))])[0]
            if len(ys):
                put(image, px, ys[0] - 1, greens[2 + (px // 3) % 2])

    def frond(image, x, y, reach, height, k, p, lean):
        sway = 1.3 * math.sin(TAU * (p + k))
        for step in range(height):
            q = step / height
            fx = x + lean * reach * q**1.6 + sway * q**2
            fy = y - height * math.sin(q * 1.75) / math.sin(1.45)
            put(image, fx, fy, greens[0])
            if step > 3 and step % 3 == 0:
                leaf = int((1 - q) * 7) + 2
                for d in range(1, leaf):
                    put(image, fx - d, fy + d * 0.45, greens[3 if d < leaf - 1 else 2])
                    put(image, fx + d, fy + d * 0.45, greens[2 if d < leaf - 1 else 1])

    motes = [(noise.uniform(8, 152), noise.uniform(4, 100), noise.random()) for _ in range(16)]
    frames = []
    for t in range(n):
        p = t / n
        image = still.copy()
        paint(image, disc_mask(88, 108, 46, 3.4) & (THRESHOLD > 0.3), rgb("#8E5F49"))
        inside = image.copy()
        inside[jar] = dithered(0.3 + 2.2 * beam + 0.6, ramp("#C9CDB8", "#D8DBC6", "#E6E6D2"))[jar]
        image[jar] = inside[jar]
        image[soil] = rgb("#6A4638")
        image[soil & (specks > 0.90)] = rgb("#8A6150")
        image[soil & (specks < 0.12)] = rgb("#4F332D")
        for y in range(99, base + 1, 3):  # pebbles
            for x in range(left + 2, right - 2, 5):
                stone = disc_mask(x + (y % 2) * 2, y + 1, 2.3, 1.6) & drain
                paint(image, stone, rgb(("#B9A79E", "#CDB9AE", "#9C8B88")[(x + y) % 3]))
        frond(image, 66, 84, 14, 40, 0.0, p, -1)
        frond(image, 70, 84, 6, 50, 0.3, p, 1)
        frond(image, 72, 84, 20, 36, 0.6, p, 1)
        moss(image, 60, 86, 15, 9)
        moss(image, 100, 87, 15, 10)
        moss(image, 80, 88, 12, 6)
        # Mushrooms.
        for x, foot, stem, cap in ((93, 80, 14, 8), (105, 82, 8, 5)):
            rect(image, x - 1, foot - stem, x + 1, foot, rgb("#F3E2CA"))
            rect(image, x + 1, foot - stem, x + 1, foot, rgb("#D3B9A2"))
            dome = disc_mask(x, foot - stem, cap, cap * 0.85) & (foot - stem >= YY)
            paint(image, dome, rgb("#C4635A"))
            paint(
                image,
                dome & disc_mask(x - 2, foot - stem - 2, cap * 0.7, cap * 0.55),
                rgb("#DB8573"),
            )
            paint(image, edge(dome, 0, 1), rgb("#8E4148"))
            for dx, dy in ((-4, -2), (0, -4), (4, -2), (-1, -1)):
                if abs(dx) < cap - 2:
                    rect(
                        image,
                        x + dx,
                        foot - stem + dy,
                        x + dx + 1,
                        foot - stem + dy,
                        rgb("#FBEFE0"),
                    )
        # Snail: stretches, then pulls its shell along.
        travel = 10 * (0.5 - 0.5 * math.cos(TAU * p))
        facing = 1 if t < n / 2 else -1
        sx = int(68 + travel)
        stretch = 1 if t % 8 < 4 else 0
        rect(image, sx - 5 - stretch, 82, sx + 6 + stretch, 83, rgb("#E2B48E"))
        hx = sx + facing * (6 + stretch)
        rect(image, hx - 1, 79, hx + 1, 82, rgb("#E2B48E"))
        put(image, hx - 1, 77, rgb("#8E5F49"))
        put(image, hx + 1, 77, rgb("#8E5F49"))
        put(image, hx - 1, 78, rgb("#E2B48E"))
        put(image, hx + 1, 78, rgb("#E2B48E"))
        shell = disc_mask(sx - facing, 78, 5, 4.6)
        paint(image, shell, rgb("#8C6AA0"))
        paint(image, disc_mask(sx - facing - 1, 77, 3.2, 3), rgb("#B393C2"))
        paint(image, disc_mask(sx - facing, 78, 1.4, 1.2), rgb("#6A4C7C"))
        # A drop condenses, runs down the glass and vanishes in the moss.
        q = (p * 1.0) % 1
        drop = 34 + 46 * max(0, q - 0.35) / 0.65
        put(image, 108, drop, rgb("#FFFFFF"))
        rect(image, 108, drop + 1, 108, drop + 2, rgb("#A9C0C4"))
        # Glass: outline, highlights, cork.
        outline = edge(jar, 1, 0) | edge(jar, -1, 0) | edge(jar, 0, 1) | edge(jar, 0, -1)
        paint(image, outline, rgb("#8FA5A6"))
        paint(image, edge(jar, -1, 0), rgb("#C9DAD8"))
        rect(image, 48, 40, 49, 74, rgb("#FFFFFF"))
        rect(image, 51, 40, 51, 60, rgb("#F4F6EE"))
        rect(image, 48, 78, 49, 80, rgb("#FFFFFF"))
        rect(image, 113, 66, 113, 92, rgb("#F4F6EE"))
        rect(image, cx - 25, 17, cx + 25, 22, rgb("#C9DAD8"))
        rect(image, cx - 25, 22, cx + 25, 22, rgb("#8FA5A6"))
        rect(image, cx - 21, 7, cx + 21, 16, rgb("#C9976B"))
        rect(image, cx - 21, 7, cx + 21, 8, rgb("#E8C79C"))
        rect(image, cx + 14, 9, cx + 21, 16, rgb("#A67254"))
        for x, y in ((66, 11), (73, 13), (81, 10), (88, 14), (70, 15), (94, 12)):
            rect(image, x, y, x + 1, y, rgb("#A67254"))
        for x, y, k in motes:  # dust in the sunbeam
            mx, my = x + 5 * math.sin(TAU * (p + k)), y - 4 * math.cos(TAU * (p + k))
            if beam[int(my) % H, int(mx) % W] > 0.25 and math.sin(TAU * (p + 2 * k)) > -0.4:
                put(image, mx, my, rgb("#FFFFFF"))
        frames.append(image)
    return Loop(frames, 110)


SCENE = Scene(
    key="terrarium",
    name="Terrarium",
    about="A small forest in a jar. The snail makes its way, a drop runs down the glass.",
    draw=draw,
    clock=ClockSpot(6, 112, rgb("#F6EADD"), rgb("#8E5F49")),
    lantern=(146, 101),
    follows_weather=False,
)
