"""Mountains, pines and water, shared by the landscape scenes."""

import random

import numpy as np

from .canvas import XX, YY, Colour, H, Mask, Picture, W, put, rect, triangle_wave


def mountain(
    image: Picture,
    covered: Mask,
    peak: tuple[float, float],
    base: int,
    slopes: tuple[float, float],
    colours: list[Colour],
    snow: float,
    seed: int,
) -> None:
    """One faceted peak: warm lit faces on the left, cool shadow on the right."""
    lit_low, lit, lit_high, shade, shade_low, snow_lit, snow_shade = colours
    px, py = peak
    left, right = slopes
    phase = random.Random(seed).random()
    rows = YY - py
    inside = (rows >= 0) & (base >= YY)
    wobble = 1.6 * triangle_wave(rows / 9 + phase) + 0.8 * triangle_wave(rows / 4 + phase)
    angle = (XX - px + wobble * np.minimum(1, rows / 8)) / np.maximum(rows, 1)
    inside &= (angle >= -left) & (angle <= right)
    spine = 0.10 * triangle_wave(rows / 13 + phase)
    image[inside & (angle < spine)] = lit
    image[inside & (angle < -0.52 * left + spine)] = lit_low
    image[inside & (angle >= spine - 0.16) & (angle < spine)] = lit_high
    image[inside & (angle >= spine)] = shade
    image[inside & (angle >= 0.5 * right + spine)] = shade_low
    if snow:
        limit = snow + 4 * triangle_wave(XX / 7 + phase) + 2 * triangle_wave(XX / 3)
        cap = inside & (rows < limit)
        image[cap & (angle < spine)] = snow_lit
        image[cap & (angle >= spine)] = snow_shade
    covered |= inside


def pine(
    image: Picture,
    x: int,
    foot: int,
    height: int,
    dark: Colour,
    rim: Colour | None,
    side: int = 1,
    snow: Colour | None = None,
) -> None:
    """A spruce; `side` is where the rim light comes from, `snow` loads its tiers."""
    for step in range(height):
        y = foot - step
        tier = step % 6
        half = max(0, int((height - step) * 0.36 * (1.0 - 0.10 * tier) - 0.4))
        rect(image, x - half, y, x + half, y, dark)
        if snow is not None and half > 0 and tier in (4, 5):
            # Snow holds on the outer branches, in patches, more on the lit side.
            patch = (step // 6 * 5 + x) % 4
            rect(image, x - half, y, x - half // 3 + patch - 2 * (tier == 4), y, snow)
            if tier == 5 and half > 3:
                rect(image, x + half - 1 - patch // 2, y, x + half, y, snow)
        elif rim is not None and half > 0 and tier < 2:
            put(image, x + side * half, y, rim)
    put(image, x, foot - height, snow or dark)
    rect(image, x, foot, x, foot + 2, dark)


def tree_line(
    image: Picture, covered: Mask, top: int, base: int, colour: Colour, snow: Colour | None = None
) -> None:
    """A distant forest along a shore."""
    waves = 1.5 * triangle_wave(XX[0] / 23) + triangle_wave(XX[0] / 7)
    tops = top + np.round(waves).astype(int)
    for x in range(W):
        crown = tops[x] - (2 + (x * 7) % 3 if x % 3 == 0 else 0)
        rect(image, x, crown, x, base, colour)
        if snow is not None and x % 3 == 0:
            rect(image, x, crown, x, crown + 1, snow)
        covered[crown : base + 1, x] = True


def mirrored(
    image: Picture, shore: int, tint: tuple[float, float, float], stretch: float = 1.75
) -> Picture:
    """The water under `shore`: the picture above it, upside down and tinted."""
    water = np.zeros_like(image)
    for y in range(shore + 1, H):
        source = max(0, shore - int((y - shore) * stretch))
        water[y] = (image[source] * np.array(tint)).astype(np.uint8)
    return water
