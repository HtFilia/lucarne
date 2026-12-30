"""Tiny homelab: an isometric room where the rack, the prices and the robot live."""

import math
import random

import numpy as np

from .canvas import (
    TAU,
    XX,
    YY,
    disc_mask,
    dithered,
    line,
    paint,
    polygon_mask,
    put,
    ramp,
    rect,
    rgb,
    triangle_wave,
)
from .scene import ClockSpot, Loop, Scene
from .sky import Weather, tone_colour


class Iso:
    """2:1 isometric drawing: x goes right-down, y goes left-down, z goes up."""

    def __init__(self, image, ox, oy):
        self.image, self.ox, self.oy = image, ox, oy

    def point(self, x, y, z=0):
        return self.ox + int(x) - int(y), self.oy + (int(x) + int(y)) // 2 - int(z)

    def dot(self, x, y, z, colour):
        put(self.image, *self.point(x, y, z), colour)

    def flat(self, x0, y0, w, d, z, colour):
        for x in range(x0, x0 + w):
            for y in range(y0, y0 + d):
                self.dot(x, y, z, colour(x, y) if callable(colour) else colour)

    def side_x(self, x, y0, d, z0, h, colour):
        """Face looking right (constant x)."""
        for y in range(y0, y0 + d):
            for z in range(z0, z0 + h):
                self.dot(x, y, z, colour(y - y0, z - z0) if callable(colour) else colour)

    def side_y(self, y, x0, w, z0, h, colour):
        """Face looking left (constant y)."""
        for x in range(x0, x0 + w):
            for z in range(z0, z0 + h):
                self.dot(x, y, z, colour(x - x0, z - z0) if callable(colour) else colour)

    def box(self, x, y, z, w, d, h, top, left, right):
        self.side_y(y + d - 1, x, w, z, h, left)
        self.side_x(x + w - 1, y, d, z, h, right)
        self.flat(x, y, w, d, z + h - 1, top)


def draw(weather: Weather) -> Loop:
    n = 40
    noise = random.Random(8)
    walk = [100.0]
    for _ in range(79):
        walk.append(walk[-1] + noise.gauss(0, 1))
    price = [walk[i] + (walk[0] - walk[79]) * i / 79 for i in range(80)]
    low, high = min(price), max(price)
    price = [int(1 + 10 * (value - low) / (high - low)) for value in price]
    leds = [
        (row, col, noise.random(), noise.choice([1, 2, 3])) for row in range(6) for col in range(5)
    ]

    background = dithered(
        2.6 * np.clip(1 - np.hypot((XX - 80) * 0.8, YY - 66) / 92, 0, 1),
        ramp("#1E1B26", "#262230", "#302A3E"),
    )
    # Outside the little window. The room itself doesn't change.
    sky = ramp("#EDC6A9", "#CF9C96", "#AD7885", "#6D4C6F")
    ground, drop = rgb("#4A3F62"), rgb("#C9D3EC")
    if weather is not Weather.CLEAR:
        sky = [tone_colour(colour, weather) for colour in sky]
        ground = rgb("#D9D2E4") if weather is Weather.SNOW else tone_colour(ground, weather)
    if weather is Weather.FOG:
        sky = ramp("#B5A6B6", "#B5A6B6", "#A595A8", "#93839A")
    if weather is Weather.SNOW:
        drop = rgb("#FFFFFF")
    drops = [(noise.randint(1, 21), noise.random()) for _ in range(16 if weather.wet else 12)]
    speed = 5 if weather.wet else 2
    frames = []
    for t in range(n):
        p = t / n
        image = background.copy()
        iso = Iso(image, 80, 54)
        size = 64
        # Walls, skirting, floor.
        iso.side_x(0, 0, size, 0, 50, lambda y, z: rgb("#54496E") if z > 2 else rgb("#3B3350"))
        iso.side_y(0, 0, size, 0, 50, lambda x, z: rgb("#6A5C86") if z > 2 else rgb("#4A4064"))
        iso.side_x(0, 0, size, 49, 1, rgb("#8577A6"))
        iso.side_y(0, 0, size, 49, 1, rgb("#A394C4"))
        iso.flat(0, 0, size, size, 0, lambda x, y: rgb("#A5745A") if (y % 8) else rgb("#8A5D4B"))
        iso.box(
            0,
            0,
            -4,
            size,
            size,
            4,
            lambda x, y: (
                rgb("#8A5D4B")
                if y % 8 == 0
                else (rgb("#B07F62") if (x // 21 + y // 8) % 3 == 0 else rgb("#A5745A"))
            ),
            rgb("#6B463C"),
            rgb("#553731"),
        )

        def rug(x, y):
            border = min(x - 20, 51 - x, y - 24, 55 - y)
            return (
                rgb("#D9A0A0")
                if border in (1, 2)
                else rgb("#7E6BAE")
                if (x + y) % 8
                else rgb("#9885C8")
            )

        iso.flat(20, 24, 32, 32, 0, rug)

        # Window on the left wall: dusk outside.
        falling = set()
        if weather.wet or weather is Weather.SNOW:
            for column, phase in drops:
                height = 20 - int(((phase + speed * p) % 1) * 20)
                falling |= (
                    {(column, height), (column, height + 1)} if weather.wet else {(column, height)}
                )

        def pane(y, z):
            if y in (0, 11, 22) or z in (0, 10, 20):
                return rgb("#E4D3C4")
            if (y, z) in falling:
                return drop
            ridge = 5 + 3 * triangle_wave(y / 11)
            return ground if z < ridge else sky[min(3, max(0, int((z - 5) / 4)))]

        iso.side_x(0, 34, 23, 20, 21, pane)

        # Rack against the left wall, blinking as the services work.
        def rack(y, z):
            if y in (0, 17) or z in (0, 41):
                return rgb("#201D28")
            unit, inner = divmod(z - 1, 7)
            if inner == 0:
                return rgb("#201D28")
            if inner == 4 and unit < 6:
                for row, col, k, laps in leds:
                    if row == unit and y == 3 + col * 2:
                        on = (k + laps * p) % 1 < 0.55
                        colours = ("#8FE0A4", "#F2C46D", "#8FC7F2")
                        return rgb(colours[(row + col) % 3]) if on else rgb("#3B3745")
            if inner == 2 and y > 12:
                return rgb("#6E6880")
            return rgb("#4A4557") if inner < 6 else rgb("#5D576C")

        iso.box(1, 8, 0, 15, 18, 42, rgb("#5D576C"), rgb("#2C2836"), rack)

        # Desk with a monitor (prices scroll by), lamp, and a tiny MiniToo.
        for x, y in ((29, 2), (57, 2), (29, 17), (57, 17)):
            iso.box(x, y, 0, 2, 2, 16, rgb("#6B463C"), rgb("#6B463C"), rgb("#553731"))
        iso.box(27, 1, 16, 34, 19, 3, rgb("#D6A77C"), rgb("#B5835A"), rgb("#8E6448"))
        iso.box(41, 5, 19, 5, 3, 3, rgb("#5D576C"), rgb("#4A4557"), rgb("#2C2836"))

        def screen(x, z):
            if x in (0, 23) or z in (0, 15):
                return rgb("#2C2836")
            offset = (x + 2 * t) % 80
            level, previous = price[offset], price[offset - 1]
            if min(level, previous) <= z - 1 <= max(level, previous):
                return rgb("#8FE0A4") if level >= previous else rgb("#F09A9A")
            return rgb("#33304A") if z % 4 else rgb("#3E3A58")

        iso.box(32, 5, 22, 24, 2, 16, rgb("#5D576C"), screen, rgb("#201D28"))
        iso.box(
            33,
            11,
            19,
            15,
            6,
            1,
            lambda x, y: (
                rgb("#F3E2CA")
                if x in (33, 47) or y in (11, 16)
                else (rgb("#8577A6") if (x // 2 + y) % 3 == 0 else rgb("#B9A9CC"))
            ),
            rgb("#B9A79E"),
            rgb("#A48D86"),
        )
        iso.box(
            52,
            10,
            19,
            6,
            5,
            7,
            rgb("#F0A7A0"),
            lambda x, z: (
                ramp("#F8D594", "#AE9FDB", "#8FE0A4")[(x + z + t // 4) % 3]
                if 1 <= x <= 4 and 2 <= z <= 5
                else rgb("#E8D9CC")
            ),
            rgb("#B9A79E"),
        )
        # Chair.
        iso.box(40, 27, 0, 2, 2, 8, rgb("#2C2836"), rgb("#2C2836"), rgb("#201D28"))
        iso.box(35, 22, 8, 12, 11, 3, rgb("#8FB39A"), rgb("#6E927B"), rgb("#56735F"))
        # Plant beside the desk.
        iso.box(4, 50, 0, 8, 8, 7, rgb("#5A3B32"), rgb("#D08C6C"), rgb("#A9694F"))
        px, py = iso.point(8, 54, 8)
        for k, (dx, dy) in enumerate(
            ((-8, -10), (-4, -16), (1, -19), (5, -15), (8, -9), (-10, -4), (10, -4))
        ):
            sway = round(0.8 * math.sin(TAU * (p + k / 7)))
            line(image, px, py, px + dx + sway, py + dy, rgb("#56735F"))
            paint(image, disc_mask(px + dx + sway, py + dy, 3, 2.2), rgb("#6FA07F"))
            paint(image, disc_mask(px + dx + sway - 1, py + dy - 1, 1.6, 1), rgb("#A5D0AC"))
        # The robot vacuum does its rounds.
        angle = TAU * p
        x, y = 38 + 17 * math.cos(angle), 44 + 12 * math.sin(angle)
        cx, cy = iso.point(x, y, 0)
        paint(image, disc_mask(cx, cy + 1, 7, 3.6), rgb("#2C2836"))
        paint(image, disc_mask(cx, cy - 1, 7, 3.6), rgb("#E8D9CC"))
        paint(image, disc_mask(cx, cy - 2, 5, 2.2), rgb("#CDB9BD"))
        put(image, cx, cy - 2, rgb("#8FE0A4") if t % 8 < 5 else rgb("#56735F"))
        # Hanging lamp.
        lx, ly = iso.point(46, 30, 72)
        rect(image, lx, 0, lx, ly, rgb("#201D28"))
        paint(
            image,
            polygon_mask([(lx - 3, ly), (lx + 3, ly), (lx + 8, ly + 6), (lx - 8, ly + 6)]),
            rgb("#D9A0A0"),
        )
        rect(image, lx - 7, ly + 7, lx + 7, ly + 7, rgb("#FCE8BC"))
        frames.append(image)
    return Loop(frames, 100)


SCENE = Scene(
    key="tiny-homelab",
    name="Tiny homelab",
    about="A room in a box: the rack blinks, prices scroll, the robot vacuums.",
    draw=draw,
    clock=ClockSpot(4, 5, rgb("#A394C4"), None),
    lantern=(69, 19),
)
