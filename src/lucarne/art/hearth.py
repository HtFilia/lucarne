"""Hearth: a fire, a cat asleep on the rug, and the weather at the window."""

import math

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
from .sky import Falling, Weather, tone

FLOOR = 100
FIRE = (56, 88)


def draw(weather: Weather) -> Loop:
    n = 36
    room = _room(weather)
    falling = Falling(weather, amount=0.8) if weather.wet or weather is Weather.SNOW else None
    pane = np.zeros((H, W), bool)
    pane[17:51, 113:147] = True
    pane[33:35, :] = False
    pane[:, 129:131] = False
    drops = ramp("#8C93B4", "#C3C9DE", "#F4F1F6")
    warmth = np.clip(1 - np.hypot((XX - FIRE[0]) * 0.72, (YY - FIRE[1] - 6) * 1.0) / 78, 0, 1)
    frames = []
    for t in range(n):
        p = t / n
        flicker = 0.55 * math.sin(TAU * 4 * p) + 0.45 * math.sin(TAU * (7 * p + 0.2))
        image = room.copy()
        if falling:
            falling.draw(image, p, drops, pane)
        if weather is Weather.STORM and t in (20, 21, 24):
            image[pane] = rgb("#C9C6E4")
        # The fire lights the room, a little more or a little less each frame.
        share = np.clip(warmth**1.6 * (0.40 + 0.07 * flicker), 0, 0.6) * 5
        level = np.floor(share)
        level += (share - level - 0.5) * 2 + 0.5 > THRESHOLD
        light = (level / 5)[..., None] * (~pane)[..., None]
        image = np.round(image * (1 - light) + np.array((240, 150, 84)) * light).astype(np.uint8)
        _fire(image, p)
        _cat(image, p)
        frames.append(image)
    return Loop(frames, 100)


def _room(weather: Weather) -> Picture:
    image = dithered(YY / FLOOR * 2.2, ramp("#3B2F3E", "#443545", "#4D3C4A"))
    for x in range(0, W, 16):  # panelled wall
        rect(image, x, 62, x, FLOOR, rgb("#372B39"))
    rect(image, 0, 60, W - 1, 61, rgb("#5E4854"))
    rect(image, 0, FLOOR, W - 1, H - 1, rgb("#6B4A40"))
    rect(image, 0, FLOOR, W - 1, FLOOR, rgb("#8A6250"))
    for y in range(FLOOR + 5, H, 7):
        rect(image, 0, y, W - 1, y, rgb("#573B37"))
        for x in range((y * 13) % 31, W, 37):
            rect(image, x, y - 6, x, y, rgb("#573B37"))
    # Chimney breast in stone.
    stones = ramp("#6E6472", "#7D7280", "#8E828D", "#5E5563")
    rect(image, 22, 0, 90, FLOOR, stones[3])
    for row, y in enumerate(range(0, FLOOR, 8)):
        for column, x in enumerate(range(22 - (row % 2) * 7, 90, 14)):
            shade = stones[(row * 5 + column * 3) % 3]
            rect(image, max(22, x + 1), y + 1, min(90, x + 13), y + 7, shade)
            rect(image, max(22, x + 1), y + 1, min(90, x + 13), y + 1, stones[2])
    opening = (np.abs(XX - 56) <= 23) & (YY >= 66) & (FLOOR > YY)
    opening |= disc_mask(56, 67, 23, 13) & (YY < 68)
    arch = disc_mask(56, 67, 28, 18) & (YY < 68) | (np.abs(XX - 56) <= 28) & (YY >= 67) & (
        FLOOR > YY
    )
    paint(image, arch, rgb("#A29299"))
    paint(image, arch & (triangle_wave(np.arctan2(YY - 67, XX - 56) * 2.6) > 0.72), rgb("#6E6472"))
    paint(image, opening, rgb("#1D1519"))
    paint(image, opening & (YY > 80), rgb("#2B1C1C"))
    rect(image, 16, 44, 96, 49, rgb("#8E6448"))  # mantel
    rect(image, 16, 44, 96, 45, rgb("#B98360"))
    rect(image, 18, 50, 94, 50, rgb("#4F3A3E"))
    # On the mantel: books and a plant.
    for x, height, code in (
        (22, 13, "#7B536B"),
        (26, 15, "#56735F"),
        (30, 12, "#6A6799"),
        (34, 14, "#A9694F"),
    ):
        rect(image, x, 44 - height, x + 3, 43, rgb(code))
        rect(image, x, 46 - height, x + 3, 46 - height, rgb("#E9D8BE"))
    rect(image, 82, 36, 89, 43, rgb("#C4785C"))
    for dx, dy in ((-3, -6), (0, -9), (3, -7), (-5, -2), (5, -3), (1, -4)):
        paint(
            image, disc_mask(85.5 + dx, 34 + dy, 2.6, 1.9), rgb("#6FA07F" if dx % 2 else "#86B493")
        )
    _window(image, weather)
    # Rug, log basket.
    rug = disc_mask(86, 114, 46, 9.5)
    paint(image, rug, rgb("#8D5A66"))
    paint(image, disc_mask(86, 114, 42, 8), rgb("#D9B79B"))
    paint(image, disc_mask(86, 114, 39.5, 7), rgb("#8D5A66"))
    paint(image, disc_mask(86, 114, 26, 4.4), rgb("#A8707A"))
    rect(image, 2, 90, 17, 104, rgb("#7A5442"))
    for x in range(2, 18, 3):
        rect(image, x, 90, x, 104, rgb("#5F4036"))
    for x, y in ((5, 88), (10, 86), (15, 88), (8, 84), (13, 83)):
        paint(image, disc_mask(x, y, 3, 2.8), rgb("#6B463C"))
        paint(image, disc_mask(x, y, 2, 1.8), rgb("#D6A77C"))
        put(image, x, y, rgb("#8E6448"))
    return image


def _window(image: Picture, weather: Weather) -> None:
    sky = tone(
        dithered((YY - 15) / 36 * 3.4, ramp("#2B3054", "#444270", "#6D5B86", "#A67C93")), weather
    )
    x0, y0, x1, y1 = 113, 17, 146, 50
    image[y0 : y1 + 1, x0 : x1 + 1] = sky[y0 : y1 + 1, x0 : x1 + 1]
    hills = 41 + 3 * triangle_wave(XX / 23) + triangle_wave(XX / 7)
    ground = rgb("#D5D0E0") if weather is Weather.SNOW else rgb("#2A2742")
    inside = (x0 <= XX) & (x1 >= XX) & (y0 <= YY) & (y1 >= YY)
    paint(image, inside & (hills <= YY), ground)
    if weather is Weather.CLEAR:
        paint(image, inside & disc_mask(138, 24, 4), rgb("#F6DFC0"))
        for x, y in ((117, 21), (125, 28), (122, 19), (134, 37), (143, 33)):
            put(image, x, y, rgb("#D6DDF0"))
    elif weather in (Weather.CLOUDS, Weather.FOG):
        for x, y, r in ((121, 26, 7), (138, 23, 8), (130, 36, 9)):
            paint(image, inside & disc_mask(x, y, r, r * 0.4), rgb("#7D7698"))
    frame, light = rgb("#8E6448"), rgb("#B98360")
    for a, b, c, d in (
        (109, 13, 150, 16),
        (109, 51, 150, 54),
        (109, 13, 112, 54),
        (147, 13, 150, 54),
        (129, 13, 130, 54),
        (109, 33, 150, 34),
    ):
        rect(image, a, b, c, d, frame)
    rect(image, 109, 13, 150, 13, light)
    rect(image, 107, 54, 152, 56, light)
    for side, sign in ((104, 1), (155, -1)):  # curtains
        for row in range(11, 60):
            width = 5 + round(1.6 * math.sin(row / 9))
            a, b = sorted((side, side + sign * width))
            rect(image, a - 2, row, b, row, rgb("#7E5A72"))
            rect(image, a + (row // 3) % 2, row, a + (row // 3) % 2, row, rgb("#99718A"))


def _fire(image: Picture, p: float) -> None:
    x, y = FIRE
    for lx, ly, half in ((x - 5, y + 9, 15), (x + 6, y + 8, 13), (x, y + 5, 11)):
        rect(image, lx - half, ly - 1, lx + half, ly + 2, rgb("#4F332D"))
        rect(image, lx - half, ly - 1, lx + half, ly - 1, rgb("#8A5D4B"))
        paint(image, disc_mask(lx - half, ly + 0.5, 1.6, 2), rgb("#C9976B"))
    layers = (
        ("#8E3A2C", 17, 25),
        ("#C9502F", 14, 21),
        ("#F0873C", 10.5, 16),
        ("#FBC765", 7, 11),
        ("#FFF0BE", 3.4, 6),
    )
    for code, half, height in layers:
        for column in range(-18, 19):
            reach = 1 - (abs(column) / half) ** 1.7
            if reach <= 0:
                continue
            lick = (
                0.70
                + 0.20 * math.sin(TAU * (2 * p + column * 0.17))
                + 0.14 * math.sin(TAU * (5 * p - column * 0.31))
            )
            rect(image, x + column, y + 5 - height * reach * lick, x + column, y + 5, rgb(code))
    for k in range(6):
        q = (p * 2 + k / 6) % 1
        if q < 0.8:
            sx = x + 9 * math.sin(TAU * (k * 0.41 + q * 0.5))
            put(image, sx, y - 8 - 12 * q, rgb("#FBC765" if q < 0.4 else "#C9502F"))


def _cat(image: Picture, p: float) -> None:
    """Curled up; only its side and the tip of an ear move."""
    breath = 0.8 * math.sin(TAU * p)
    fur, dark, warm = rgb("#4B4253"), rgb("#39323F"), rgb("#E39A5E")
    body = disc_mask(92, 109 - breath / 2, 17, 7.6 + breath / 2) & (YY <= 115)
    head = disc_mask(78, 110, 6.6, 5.2)
    flick = 1 if 0.42 < p < 0.5 else 0
    ears = polygon_mask([(73, 107), (73 - flick, 101), (77, 105)])
    ears |= polygon_mask([(79, 105), (83, 101), (83, 108)])
    tail = np.zeros((H, W), bool)
    for step in range(40):
        q = step / 39
        tail |= disc_mask(106 - 24 * q, 112 + 3.6 * math.sin(math.pi * q), 2.3)
    for mask in (body, tail, head | ears):
        paint(image, mask, fur)
        paint(image, edge(mask, 1, 0) | edge(mask, 0, 1), dark)
        paint(image, edge(mask, -1, 0) | (edge(mask, 0, -1) & (XX < 96)), warm)
    for x in (88, 94, 100):
        rect(image, x, 104, x + 1, 106, dark)
    rect(image, 74, 110, 76, 110, dark)
    rect(image, 79, 110, 81, 110, dark)
    put(image, 77, 112, rgb("#D9A0A0"))


SCENE = Scene(
    key="hearth",
    name="Hearth",
    about="A fire, a cat asleep on the rug, and tonight's weather at the window.",
    draw=draw,
    clock=ClockSpot(112, 68, rgb("#F2C48E"), rgb("#2E2430")),
    lantern=(147, 93),
)
