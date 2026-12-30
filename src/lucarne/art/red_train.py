"""Red train: a small train crosses a stone viaduct between golden larches."""

import math
import random

import numpy as np

from .canvas import (
    TAU,
    THRESHOLD,
    XX,
    YY,
    Colour,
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
from .land import mountain
from .scene import ClockSpot, Loop, Scene
from .sky import Air, Weather, tone

SKY = ramp("#8FA3C4", "#A9B8D0", "#C6CBD8", "#E3D8D6", "#F3E2CC")
FAR = ramp("#9C9DBB", "#ADABC4", "#C0BACD", "#868BAE", "#7D82A6", "#F7F0EE", "#C4C8DD")
VALLEY = 84
DECK = 66  # top of the viaduct


def draw(weather: Weather) -> Loop:
    n = 72
    air = Air(
        weather,
        n,
        clouds={
            Weather.CLOUDS: ramp("#A9AEC6", "#C9C9D8", "#F1E8E2"),
            Weather.RAIN: ramp("#6E7690", "#80879F", "#989DB2"),
            Weather.STORM: ramp("#4B5169", "#5A6078", "#73788E"),
            Weather.SNOW: ramp("#A5A9BE", "#BDBFD0", "#D9D8E2"),
        }.get(weather),
        haze={
            Weather.CLOUDS: rgb("#C9C9D8"),
            Weather.FOG: rgb("#DAD6DC"),
            Weather.RAIN: rgb("#949AAE"),
            Weather.SNOW: rgb("#CFD0DC"),
            Weather.STORM: rgb("#6A7086"),
        }.get(weather),
    )
    snowing = weather is Weather.SNOW
    sky = tone(dithered(YY / VALLEY * 4.4, SKY), weather)
    far, far_mask = np.zeros((H, W, 3), np.uint8), np.zeros((H, W), bool)
    for peak, slopes, snow, seed in (((22, 40), (1.1, 1.0), 15, 5), ((64, 30), (0.9, 0.9), 20, 2),
                                     ((112, 42), (1.1, 1.1), 13, 9)):  # fmt: skip
        mountain(far, far_mask, peak, 100, slopes, FAR, snow + 8 * snowing, seed)
    far = tone(far, weather)
    woods, woods_mask = _woods(air, snowing)
    arches, arches_mask = _viaduct(air, snowing)

    noise = random.Random(3)
    leaves = [(noise.uniform(0, W), noise.random(), noise.random()) for _ in range(12)]
    frames = []
    for t in range(n):
        p = t / n
        image = sky.copy()
        air.behind(image, t, p, VALLEY, 88)
        image[far_mask] = far[far_mask]
        air.between(image, p, 46, 92, 0.6, 1.1)
        image[woods_mask == 1] = woods[woods_mask == 1]
        air.between(image, -p, 70, 112, 0.35, 0.9)
        _river(image, air, p)
        _train(image, air, p, snowing)
        image[arches_mask] = arches[arches_mask]
        image[woods_mask == 2] = woods[woods_mask == 2]
        if not (weather.wet or snowing):
            for x, k, sway in leaves:
                y = ((k + p) % 1) * (H + 6) - 3
                lx = (x + 5 * math.sin(TAU * (p * 2 + sway)) - y * 0.25) % W
                put(image, lx, y, air.light("#E9B25C" if sway < 0.6 else "#D98A4A"))
        air.fall(image, p)
        air.in_front(image, p)
        frames.append(image)
    return Loop(frames, 100)


def _larch(
    image: Picture,
    mask: np.ndarray,
    plane: int,
    spot: tuple[int, int, int],
    tones: list[Colour],
) -> None:
    """Drooping tiers, lit from the left, with needles scattered by chance."""
    x, foot, height = spot
    dark, body, light, crown = tones
    noise = random.Random(x * 131 + foot)
    for step in range(height):
        y = foot - step
        tier = step % 5
        half = int((height - step) * 0.31 * (1.06 - 0.11 * tier) + noise.random() * 0.9)
        if not 0 <= y < H:
            continue
        for dx in range(-half, half + 1):
            if not 0 <= x + dx < W:
                continue
            q = dx / max(1, half) + noise.uniform(-0.28, 0.28)
            colour = light if q < -0.30 else body if q < 0.34 else dark
            if tier == 0 and q > -0.55:  # shade under each tier
                colour = dark
            elif tier == 4 and q < -0.1:
                colour = crown
            image[y, x + dx] = colour
            mask[y, x + dx] = plane


GOLDS = [
    ("#A8683C", "#CF8E45", "#EDBE67", "#F8DC92"),
    ("#96543A", "#BD7340", "#DDA055", "#EFC27A"),
    ("#4C6458", "#64806A", "#86A07C", "#A8BC90"),
]


def _woods(air: Air, snowing: bool) -> tuple[Picture, np.ndarray]:
    """Plane 1 is behind the viaduct, plane 2 in front of it."""
    noise = random.Random(14)
    image, mask = np.zeros((H, W, 3), np.uint8), np.zeros((H, W), np.uint8)

    def tones(kind: int) -> list[Colour]:
        dark, body, light, crown = (air.light(code) for code in GOLDS[kind])
        if snowing:
            light, crown = air.light("#E4E0EA"), air.light("#FAF7FA")
        return [dark, body, light, crown]

    for x in range(W):
        top = 84 + round(3 * math.sin(x / 13) + 1.5 * math.sin(x / 5))
        rect(image, x, top, x, 108, air.light("#D5D2DF" if snowing else "#8A7048"))
        mask[top:109, x] = 1
    behind = [(noise.randint(-2, W + 2), noise.randint(86, 108)) for _ in range(120)]
    for x, foot in sorted(behind, key=lambda spot: spot[1]):
        height = min(noise.randint(12, 18), foot - DECK - 5)
        _larch(image, mask, 1, (x, foot, height), tones(noise.choice((0, 0, 1, 1, 2))))
    for x, foot, height in (
        (136, 135, 30),
        (17, 134, 36),
        (150, 133, 46),
        (2, 131, 54),
        (161, 131, 56),
    ):
        _larch(image, mask, 2, (x, foot, height), tones(x % 2))
    return image, mask


def _viaduct(air: Air, snowing: bool) -> tuple[Picture, np.ndarray]:
    image, mask = np.zeros((H, W, 3), np.uint8), np.zeros((H, W), bool)
    stone, light, dark, joint = (
        air.light(code) for code in ("#B5A091", "#D6C4AE", "#8B7674", "#A08B80")
    )
    wall = (DECK <= YY) & (YY <= 112)
    for centre in range(14, W + 20, 29):
        opening = (np.abs(XX - centre) <= 10) & (YY >= DECK + 17)
        opening |= disc_mask(centre, DECK + 17, 10.4, 11)
        wall &= ~opening
    mask |= wall
    image[wall] = stone
    rows, columns = (YY - DECK) // 4, XX + ((YY - DECK) // 4 % 2) * 4
    image[wall & ((YY - DECK) % 4 == 3)] = joint
    image[wall & (columns % 8 == 0) & ((rows + XX // 8) % 3 > 0)] = joint
    for centre in range(14, W + 20, 29):
        image[wall & (XX - centre >= 11) & (XX - centre <= 12)] = light
        image[wall & (XX - centre >= 16) & (XX - centre <= 18) & (YY > DECK + 5)] = dark
        ring = disc_mask(centre, DECK + 17, 12.4, 13) & ~disc_mask(centre, DECK + 17, 10.4, 11)
        image[ring & wall & (YY < DECK + 17)] = light
    rect(image, 0, DECK, W - 1, DECK + 1, air.light("#F6F2F6") if snowing else light)
    rect(image, 0, DECK + 2, W - 1, DECK + 2, dark)
    return image, mask


def _river(image: Picture, air: Air, p: float) -> None:
    bank = 107 + np.round(1.5 * np.sin(XX / 19)).astype(int)
    water = bank <= YY
    tones = [air.light(code) for code in ("#7F9DB0", "#6B8AA3", "#587793", "#486580")]
    image[water] = dithered((YY - 106) / 22 * 3.2, tones)[water]
    noise = random.Random(6)
    for _ in range(46):
        x, depth, k = noise.uniform(0, W), noise.random() ** 1.3, noise.random()
        y = 109 + int(18 * depth)
        cx = (x + W * p * (1 + int(depth * 2)) / 1) % (W + 12) - 6  # it flows
        if math.sin(TAU * (p * 3 + k)) > -0.5:
            shade = air.light("#DDE7EA") if k > 0.6 else air.light("#A3BCC8")
            rect(image, cx, y, cx + 1 + 4 * depth, y, shade)
    for x in range(0, W, 7):
        stone = disc_mask(x + (x * 5) % 4, 107 + (x * 3) % 3, 2.6, 1.7)
        image[stone] = air.light("#A89C98" if x % 3 else "#8C8286")


def _train(image: Picture, air: Air, p: float, snowing: bool) -> None:
    """Left to right in two thirds of the loop, then the bridge is empty."""
    q = p / 0.72
    if q > 1:
        return
    car, cars = 31, 3
    head = -4 + (W + car * cars + 12) * q
    red, red_dark, cream, glass = (
        air.light(code) for code in ("#C2443F", "#8E3238", "#F1E4D0", "#4A4F66")
    )
    y = DECK - 1
    for index in range(cars):
        right = round(head) - index * (car + 1)
        left = right - car + 1
        rect(image, left, y - 13, right, y - 2, red)
        rect(
            image,
            left + 1,
            y - 14,
            right - 1,
            y - 14,
            air.light("#F6F2F6") if snowing else red_dark,
        )
        rect(image, left, y - 5, right, y - 5, cream)
        rect(image, left, y - 2, right, y - 2, red_dark)
        for window in range(5):
            wx = left + 3 + window * 6
            if index == 0 and window == 4:
                break
            rect(
                image, wx, y - 11, wx + 3, y - 7, rgb("#FBE0A0") if (window + index) % 3 else glass
            )
        for wheel in (4, 9, 21, 26):
            rect(image, left + wheel, y - 1, left + wheel + 2, y, air.light("#33303F"))
        if index == 0:  # the engine's slanted front, its lamp and its pantograph
            for step in range(4):
                rect(image, right - 3 + step, y - 13, right, y - 13 + step, air.light("#A9B8D0"))
                put(image, right - 3 + step, y - 13 + step, red_dark)
            rect(image, right - 4, y - 11, right - 1, y - 8, glass)
            rect(image, right, y - 4, right + 1, y - 3, rgb("#FFF6DA"))
            for step in range(4):
                put(image, left + 12 + step, y - 15 - step, air.light("#4A4F66"))
                put(image, left + 12 + step, y - 21 + step, air.light("#4A4F66"))
    lamp = round(head) + 2
    beam = (lamp <= XX) & (lamp + 16 > XX) & (np.abs(YY - y + 3) <= (XX - lamp) // 5 + 1)
    glow = beam & (0.35 + (XX - lamp) / 26 < THRESHOLD)
    image[glow] = rgb("#FBE9C0")


SCENE = Scene(
    key="red-train",
    name="Red train",
    about="A little red train crosses the viaduct, golden larches all around.",
    draw=draw,
    clock=ClockSpot(114, 8, rgb("#FFF8EC"), rgb("#7D82A6")),
    lantern=(70, 99),
)
