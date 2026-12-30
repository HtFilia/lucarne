"""Last train: a lit train crosses the city under the moon."""

import math
import random

import numpy as np

from .canvas import (
    TAU,
    THRESHOLD,
    YY,
    H,
    W,
    disc_mask,
    dithered,
    edge,
    paint,
    put,
    ramp,
    rect,
    rgb,
    sprite,
)
from .scene import ClockSpot, Loop, Scene
from .sky import Falling, Weather, clouds, fog, lightning, tone


def draw(weather: Weather) -> Loop:
    n = 48
    ramp_sky = ramp("#1D1F3B", "#2A2850", "#3F3465", "#5E4577", "#865A85", "#B4778E", "#DE9F96")
    still = dithered(YY / 84 * 6.3, ramp_sky)
    moonlit = weather in (Weather.CLEAR, Weather.CLOUDS)
    noise = random.Random(21)
    if moonlit:
        moon = disc_mask(116, 28, 15.4)
        paint(still, disc_mask(116, 28, 19.4) & (THRESHOLD > 0.62), rgb("#5E4577"))
        paint(still, moon, rgb("#F6DFC0"))
        paint(still, moon & ~disc_mask(111.5, 24.5, 14.6), rgb("#E4BFA8"))
        for x, y, r in ((110, 24, 3.3), (120, 33, 2.4), (117, 19, 1.5), (108, 34, 1.5)):
            paint(still, disc_mask(x, y, r), rgb("#E4BFA8"))
        for _ in range(26):
            x, y = noise.randint(0, W - 1), noise.randint(0, 34)
            if not disc_mask(116, 28, 21)[y, x]:
                put(still, x, y, rgb("#B7A3C4" if noise.random() < 0.4 else "#6E5C95"))
    sky = still.copy()
    x = -4
    while x < W:  # far skyline
        width, top = noise.randint(8, 17), noise.randint(48, 64)
        rect(still, x, top, x + width, 88, rgb("#4B3A6A"))
        rect(still, x + width, top, x + width, 88, rgb("#6A4C7C"))
        for wy in range(top + 3, 84, 4):
            for wx in range(x + 2, x + width - 1, 3):
                if noise.random() < 0.22:
                    put(still, wx, wy, rgb("#B4778E"))
        x += width + 1
    blinking = []
    lamps = []
    towers = [
        (-3, 26, 44),
        (27, 17, 58),
        (47, 24, 36),
        (74, 14, 62),
        (91, 20, 52),
        (114, 16, 66),
        (133, 30, 46),
    ]
    for x, width, top in towers:
        rect(still, x, top, x + width, 92, rgb("#262347"))
        rect(still, x, top, x + width, top, rgb("#5E4577"))
        rect(still, x + width, top, x + width, 92, rgb("#3F3465"))
        for wy in range(top + 4, 88, 5):
            for wx in range(x + 3, x + width - 3, 5):
                roll = noise.random()
                if roll < 0.40:
                    colour = noise.choice(["#F2C46D", "#F2C46D", "#F8DFA8", "#8FC7D6"])
                    rect(still, wx, wy, wx + 1, wy + 2, rgb(colour))
                    lamps.append((wx, wy, rgb(colour)))
                    if roll < 0.06:
                        blinking.append((wx, wy, noise.random()))
                else:
                    rect(still, wx, wy, wx + 1, wy + 2, rgb("#322D59"))
    rect(still, 58, 24, 59, 36, rgb("#262347"))
    rect(still, 51, 30, 55, 36, rgb("#262347"))
    # Neon sign on the tall tower.
    rect(still, 71, 42, 77, 70, rgb("#1D1B36"))
    rect(still, 71, 42, 77, 42, rgb("#5E4577"))

    if weather is Weather.SNOW:
        for x, width, top in towers:
            rect(still, x, top - 1, x + width, top, rgb("#CFC6DC"))
    city = np.any(still != sky, axis=2)
    sky, still = tone(sky, weather), tone(still, weather)
    for wx, wy, colour in lamps:  # lit windows keep their colour in any light
        rect(still, wx, wy, wx + 1, wy + 2, colour)
    shades = {
        Weather.CLOUDS: ramp("#3F3465", "#5E4577", "#865A85"),
        Weather.RAIN: ramp("#2B2C48", "#383A58", "#4C4E6E"),
        Weather.STORM: ramp("#20213A", "#2B2C48", "#3E405E"),
        Weather.SNOW: ramp("#5E5B78", "#74708C", "#938EA8"),
    }.get(weather)
    drops = ramp("#4C4E74", "#6E7298", "#9EA4C6")
    if weather is Weather.SNOW:
        drops = ramp("#8F8AA8", "#C5BFD4", "#F6F2F4")
    falling = Falling(weather) if weather.wet or weather is Weather.SNOW else None

    deck = 90
    canal = 113
    water = dithered((YY - canal) / (H - canal) * 2.6, ramp("#17162E", "#211F40", "#2E2850"))
    ripples = [
        (
            noise.randint(0, W),
            noise.randint(canal + 2, H - 1),
            noise.randint(3, 9),
            noise.random(),
            "any",
        )
        for _ in range(70)
    ]
    ripples += [
        (
            round(noise.gauss(116, 1.5 + row * 0.35)),
            canal + 1 + row,
            noise.randint(4, 7 + row // 3),
            noise.random(),
            "moon",
        )
        for row in range(1, H - canal - 1)
        for _ in range(1 + row % 2)
    ]
    length = 3 * 52
    frames = []
    for t in range(n):
        p = t / n
        image = sky.copy()
        if shades:
            clouds(image, p, YY < 88, shades, "few" if weather is Weather.CLOUDS else "deck")
        if weather is Weather.STORM and t in (30, 31, 34):
            image[:88] = np.clip(image[:88].astype(int) + 46, 0, 255)
            lightning(image, 104, 26, 70, rgb("#F4EEFA"), 5)
        image[city] = still[city]
        if weather is Weather.FOG:
            fog(image, p, 40, 96, rgb("#8E7F9E"), 0.95)
        for wx, wy, k in blinking:
            if (p + k) % 1 < 0.3:
                rect(image, wx, wy, wx + 1, wy + 2, rgb("#322D59"))
        if t % 16 < 8:
            put(image, 58, 23, rgb("#F27E7E"))
            put(image, 59, 23, rgb("#F27E7E"))
        neon = rgb("#F08FB4") if t not in (30, 32, 33) else rgb("#7B4A73")
        letters = {
            "C": ["###", "#..", "#..", "#..", "###"],
            "A": ["###", "#.#", "###", "#.#", "#.#"],
            "F": ["###", "#..", "##.", "#..", "#.."],
            "E": ["###", "#..", "##.", "#..", "###"],
        }
        for k, letter in enumerate("CAFE"):
            sprite(image, 73, 45 + k * 6, letters[letter], {"#": neon})
        # Viaduct with arches.
        rect(image, 0, deck, W - 1, canal - 1, rgb("#1D1B36"))
        for x in range(12, W + 20, 34):
            arch = disc_mask(x, deck + 17, 12, 11) & (canal > YY)
            paint(image, arch, rgb("#3F3465"))
            paint(image, arch & (deck + 14 < YY) & (THRESHOLD > 0.5), rgb("#5E4577"))
            paint(image, edge(arch, 0, -1), rgb("#0F0E22"))
        rect(image, 0, deck, W - 1, deck, rgb("#865A85"))
        rect(image, 0, deck + 1, W - 1, deck + 3, rgb("#322D59"))
        # Train, right to left, once per loop.
        head = W + 8 - (W + length + 24) * p
        for car in range(3):
            left = int(head) + car * 52
            rect(image, left + 1, deck - 17, left + 49, deck - 3, rgb("#D9CBD0"))
            rect(image, left, deck - 15, left + 50, deck - 4, rgb("#D9CBD0"))
            rect(image, left + 1, deck - 18, left + 49, deck - 18, rgb("#8C7FA8"))
            rect(image, left, deck - 6, left + 50, deck - 4, rgb("#C06C84"))
            for window in range(5):
                wx = left + 5 + window * 9
                door = window in (1, 3)
                rect(
                    image,
                    wx,
                    deck - 14,
                    wx + (4 if door else 6),
                    deck - (4 if door else 8),
                    rgb("#F8D594") if not door else rgb("#F2B66D"),
                )
                if not door and (window + car) % 2 == 0:
                    rect(image, wx + 2, deck - 11, wx + 4, deck - 8, rgb("#5A4260"))
                    rect(image, wx + 3, deck - 12, wx + 3, deck - 12, rgb("#5A4260"))
            for wheel in (8, 14, 37, 43):
                rect(image, left + wheel, deck - 2, left + wheel + 2, deck - 1, rgb("#0F0E22"))
            if car < 2:
                rect(image, left + 51, deck - 12, left + 51, deck - 4, rgb("#5A4260"))
        rect(image, int(head) - 1, deck - 7, int(head), deck - 6, rgb("#FFF6DA"))
        # Railing and catenary in front.
        for x in range(4, W, 40):
            rect(image, x, deck - 32, x, deck, rgb("#14122A"))
            rect(image, x, deck - 30, x + 9, deck - 30, rgb("#14122A"))
        rect(image, 0, deck - 24, W - 1, deck - 24, rgb("#14122A"))
        # Canal: calm water, light broken into horizontal dashes.
        image[canal:] = water[canal:]
        rect(image, 0, canal, W - 1, canal, rgb("#0F0E22"))
        for x, y, size, k, kind in ripples:
            wave = math.sin(TAU * (p * 3 + k))
            drift = round(1.5 * math.sin(TAU * (p * 2 + k * 2)))
            left, right = x + drift - size // 2, x + drift + size // 2
            under_train = (
                kind == "any" and y < canal + 10 and int(head) + 4 < x < int(head) + length - 4
            )
            if under_train and wave > -0.6:
                rect(image, left, y, right, y, rgb("#D9A06F" if (x // 9) % 3 else "#9A7F9E"))
            elif kind == "moon" and moonlit and wave > -0.5:
                rect(image, left, y, right, y, rgb("#F6DFC0" if wave > 0.4 else "#C79A99"))
            elif kind == "any" and wave > 0.2:
                rect(image, left, y, right, y, rgb("#4B3A6A"))
        if falling:
            falling.draw(image, p, drops)
        frames.append(image)
    return Loop(frames, 100)


SCENE = Scene(
    key="last-train",
    name="Last train",
    about="A lit train crosses the viaduct once per loop, under a large moon.",
    draw=draw,
    clock=ClockSpot(6, 7, rgb("#F6DFC0"), rgb("#1D1F3B")),
    lantern=(4, 104),
)
