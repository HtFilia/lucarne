"""Window cat: a cat, a lamp and the street outside, whatever falls there."""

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
)
from .scene import ClockSpot, Loop, Scene
from .sky import Falling, Weather, clouds, fog


def draw(weather: Weather) -> Loop:
    n = 32
    wall = ramp("#1F1B21", "#2A2329", "#3A2D2F", "#523B35", "#6F4D3C")
    lamp = np.hypot((XX - 138) * 1.0, (YY - 62) * 1.1)
    still = dithered(4.2 * np.clip(1 - lamp / 92, 0, 1) ** 1.3, wall)
    x0, y0, x1, y1 = 14, 8, 112, 86
    wet = weather.wet
    night = ramp("#232742", "#2D3152", "#3C3D64", "#514C76", "#6C5F86")
    if weather in (Weather.SNOW, Weather.FOG):
        night = ramp("#3A3D5A", "#4A4C6C", "#5D5C7E", "#767090", "#9189A2")
    elif weather is Weather.STORM:
        night = ramp("#1B1E36", "#232643", "#2F3152", "#3F3E62", "#534D72")
    glass = dithered((YY - y0) / (y1 - y0) * 4.3, night)
    noise = random.Random(4)
    for x in range(x0, x1, 9):  # soft roofs across the street
        top = 58 + noise.randint(-8, 6)
        rect(glass, x, top, x + 8, y1, rgb("#292B47"))
        if weather is Weather.SNOW:
            rect(glass, x, top, x + 8, top + 1, rgb("#C9C6DA"))
        elif noise.random() < 0.5:
            rect(glass, x, top, x + 8, top, rgb("#3C3D64"))
    if weather is Weather.CLEAR:
        for x, y in ((22, 14), (35, 27), (50, 18), (57, 42), (71, 13), (102, 28), (108, 15)):
            put(glass, x, y, rgb("#D6DDF0"))
        paint(glass, disc_mask(86, 24, 8), rgb("#F6DFC0"))
        paint(glass, disc_mask(82.5, 22, 7.4), night[1])
    elif weather is Weather.CLOUDS:
        clouds(glass, 0.0, y1 >= YY, ramp("#3C3D64", "#514C76", "#6C5F86"), "few")
    bokeh = [
        (28, 66, 6, 0),
        (47, 73, 5, 1),
        (92, 64, 7, 0),
        (78, 76, 4, 2),
        (104, 74, 5, 1),
        (36, 46, 4, 2),
        (100, 42, 3, 0),
    ]
    pairs = [ramp("#8A6350", "#C99562"), ramp("#7B536B", "#B07A8C"), ramp("#5D6A86", "#8AA0B4")]
    for x, y, r, k in bokeh:
        paint(glass, disc_mask(x, y, r + 0.4), pairs[k][0])
        paint(glass, disc_mask(x, y, r - 1.6), pairs[k][1])
    drops = [
        (
            noise.uniform(x0, x1 + 20),
            noise.uniform(0, 1),
            noise.choice([2, 2, 3]),
            noise.randint(3, 6),
        )
        for _ in range(46)
    ]
    snow = Falling(Weather.SNOW, seed=6, amount=0.8)
    beads = [(noise.randint(x0 + 2, x1 - 2), noise.randint(y0 + 2, y1 - 6)) for _ in range(34)]
    window = np.zeros((H, W), bool)
    window[y0 : y1 + 1, x0 : x1 + 1] = True
    wood, wood_hi, wood_lo = rgb("#5B4038"), rgb("#8A6350"), rgb("#33262A")

    desk = ramp("#4A332E", "#6B4A3B", "#8E6448", "#B5835A")
    desk_light = np.clip(1 - np.hypot((XX - 134) * 0.8, (YY - 100) * 2.2) / 88, 0, 1)
    top_of_desk = dithered(0.2 + 3.1 * desk_light, desk)

    frames = []
    for t in range(n):
        p = t / n
        image = still.copy()
        view = glass.copy()
        height = y1 - y0 + 12
        if weather is Weather.STORM and t in (20, 21, 24):
            view[y0:58] = np.clip(view[y0:58].astype(int) + 60, 0, 255)
        if weather is Weather.SNOW:
            snow.draw(view, p, ramp("#8F8DAE", "#C9C6DA", "#F4F1F6"))
        elif weather is Weather.FOG:
            fog(view, p, 34, 96, rgb("#8E88A4"), 1.1)
        for x, k, laps, size in drops if wet else ():
            q = (k + laps * p) % 1
            y = y0 - 6 + q * height
            for step in range(size):
                put(
                    view,
                    x - (y + step - y0) * 0.22,
                    y + step,
                    rgb("#7F86AE" if laps == 3 else "#5C6290"),
                )
        for index, (x, y) in enumerate(beads if wet else ()):
            put(view, x, y, rgb("#A9B4D6"))
            put(view, x, y + 1, rgb("#5C6290"))
            if wet and index % 9 == 0:  # a few beads slide down
                slide = int(((p + index / 34) % 1) * 26)
                rect(view, x, y, x, y + slide, rgb("#5C6290"))
                put(view, x, y + slide + 1, rgb("#D6DDF0"))
        image[window] = view[window]
        # Frame and glazing bars.
        rect(image, x0 - 5, y0 - 5, x1 + 5, y0 - 1, wood)
        rect(image, x0 - 5, y0 - 5, x0 - 1, y1, wood)
        rect(image, x1 + 1, y0 - 5, x1 + 5, y1, wood)
        rect(image, x0 - 5, y0 - 5, x1 + 5, y0 - 5, wood_hi)
        rect(image, x1 + 5, y0 - 5, x1 + 5, y1, rgb("#B07F5E"))
        rect(image, x0 - 1, y0 - 1, x1 + 1, y0 - 1, wood_lo)
        rect(image, x0 - 1, y0, x0 - 1, y1, wood_lo)
        rect(image, 61, y0, 64, y1, wood)
        rect(image, 64, y0, 64, y1, wood_hi)
        rect(image, x0, 33, x1, 35, wood)
        rect(image, x0, 33, x1, 33, wood_hi)
        # Desk.
        image[88:] = top_of_desk[88:]
        rect(image, 0, 87, W - 1, 87, rgb("#C9976B"))
        rect(image, 0, 88, W - 1, 88, rgb("#B5835A"))
        for y, start in ((97, 9), (106, 41), (115, 0), (122, 63)):
            for x in range(start, W, 1):
                if (x // 23 + y) % 3 and desk_light[y, x] < 0.5:
                    put(image, x, y, desk[0])
        # Lamp: warm shade, pool of light.
        paint(image, polygon_mask([(127, 44), (147, 44), (155, 64), (119, 64)]), rgb("#E8B36E"))
        paint(image, polygon_mask([(131, 44), (141, 44), (145, 64), (127, 64)]), rgb("#F8D594"))
        rect(image, 119, 64, 155, 65, rgb("#FCE8BC"))
        rect(image, 127, 43, 147, 43, rgb("#B07F5E"))
        rect(image, 136, 66, 138, 92, rgb("#7A5442"))
        rect(image, 138, 66, 138, 92, rgb("#C9976B"))
        paint(image, disc_mask(137, 94, 11, 3), rgb("#7A5442"))
        paint(image, disc_mask(137, 93, 11, 2.4), rgb("#A87552"))
        # Books and mug.
        for x, y, w, colour, light in (
            (92, 103, 30, "#7B536B", "#A9748A"),
            (95, 98, 26, "#56735F", "#7FA088"),
            (90, 108, 34, "#6A6799", "#928EC4"),
        ):
            rect(image, x, y, x + w, y + 4, rgb(colour))
            rect(image, x, y, x + w, y, rgb(light))
            rect(image, x + w - 3, y + 1, x + w, y + 3, rgb("#E9D8BE"))
        rect(image, 101, 86, 113, 97, rgb("#D8C3AE"))
        rect(image, 109, 86, 113, 97, rgb("#F3E2CA"))
        rect(image, 101, 86, 103, 97, rgb("#A48D86"))
        rect(image, 101, 86, 113, 87, rgb("#4B2F2A"))
        for dx, dy in ((14, 89), (15, 90), (15, 91), (15, 92), (14, 93)):
            put(image, 100 + dx, dy, rgb("#F3E2CA"))
        for k in range(3):
            for step in range(22):
                q = step / 22
                x = 104 + 3 * k + (0.6 + 2.0 * q) * math.sin(TAU * (q * 0.9 - p + k / 3))
                gap = (q * 2 - 2 * p + k / 3) % 1
                if gap < 0.72 - 0.35 * q:
                    put(
                        image,
                        x,
                        84 - step,
                        rgb("#D8C8CC" if q < 0.35 else "#A394A8" if q < 0.7 else "#746A86"),
                    )
        # Cat, seen from behind, watching the rain.
        breath = 0.6 * math.sin(TAU * p)
        body = disc_mask(43, 99, 19.4 + breath, 17) | disc_mask(43, 88, 13.4 + breath * 0.5, 16)
        body |= disc_mask(43, 74, 8.4, 6)
        body &= YY <= 113
        turn = 1 if 12 <= t < 24 else 0
        head = disc_mask(43 + turn, 63, 12.4, 9.4)
        flick = 2 if t in (5, 6, 9) else 0
        ears = polygon_mask([(32 + turn, 60), (33 + turn, 47), (41 + turn, 55)])
        ears |= polygon_mask([(45 + turn, 55), (53 + turn + flick, 47 + flick), (54 + turn, 60)])
        cat = body | head | ears
        tail = np.zeros((H, W), bool)
        for step in range(60):
            q = step / 59
            x = 57 + 27 * q
            y = 109 + 3 * math.sin(q * 3.0) - 9 * q**3 * (0.75 + 0.45 * math.sin(TAU * p))
            tail |= disc_mask(x, y, 3.1 - 0.8 * q)
        paint(image, disc_mask(46, 114, 28, 3) & (THRESHOLD > 0.35), rgb("#33262A"))
        for mask in (tail, cat):
            paint(image, mask, rgb("#4B4253"))
            shade = mask & (XX < 38) & np.less(THRESHOLD, (38 - XX) / 16)
            paint(image, shade, rgb("#3A3344"))
        for y in range(82, 106, 6):  # tabby stripes
            half = 5 + (y - 82) // 5
            for dx in range(-half, half + 1):
                if cat[y + abs(dx) // 3, 43 + dx]:
                    put(image, 43 + dx, y + abs(dx) // 3, rgb("#3A3344"))
        for dx in (-4, 0, 4):
            rect(
                image,
                43 + turn + dx,
                55 + abs(dx) // 4,
                43 + turn + dx,
                58 + abs(dx) // 4,
                rgb("#3A3344"),
            )
        paint(image, edge(cat, 0, -1) | edge(tail, 0, -1), rgb("#7C74A0"))
        warm = (edge(cat, 1, 0) | edge(tail, 1, 0)) & (XX > 43)
        paint(image, warm, rgb("#D9A06F"))
        frames.append(image)
    return Loop(frames, 110)


SCENE = Scene(
    key="window-cat",
    name="Window cat",
    about="A cat watches the street from a lamplit desk. The weather happens behind the glass.",
    draw=draw,
    clock=ClockSpot(120, 14, rgb("#D9A06F"), None),
    lantern=(150, 86),
    own_weather=Weather.RAIN,
)
