"""Pixel-art toolkit for the 160x128 screen.

Everything is drawn pixel by pixel from fixed palettes: no antialiasing, no
scaling. Loops are seamless because every motion is a function of t / N.
"""

import math
from collections.abc import Mapping, Sequence

import numpy as np
from PIL import Image, ImageDraw

from ..protocol import HEIGHT as H
from ..protocol import WIDTH as W

TAU = math.tau

type Colour = tuple[int, int, int]
type Picture = np.ndarray  # H x W x 3, uint8
type Mask = np.ndarray  # H x W, bool

BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16
YY, XX = np.mgrid[0:H, 0:W]
THRESHOLD = BAYER[YY % 4, XX % 4]


def rgb(code: str) -> Colour:
    code = code.lstrip("#")
    return int(code[0:2], 16), int(code[2:4], 16), int(code[4:6], 16)


def ramp(*codes: str) -> list[Colour]:
    return [rgb(code) for code in codes]


def mixed(first: Colour, second: Colour, share: float) -> Colour:
    """`share` of the second colour in the first."""
    red, green, blue = (round(a + (b - a) * share) for a, b in zip(first, second, strict=True))
    return red, green, blue


def canvas(colour: Colour) -> Picture:
    image = np.zeros((H, W, 3), np.uint8)
    image[:] = colour
    return image


def dithered(values: np.ndarray, colours: Sequence[Colour], sharp: float = 1.7) -> Picture:
    """Map a float field (0..len-1) to a ramp; dither only around the steps."""
    values = np.clip(values, 0, len(colours) - 1.001)
    low = np.floor(values).astype(int)
    part = np.clip((values - low - 0.5) * sharp + 0.5, 0, 1)
    index = np.clip(low + (part > THRESHOLD), 0, len(colours) - 1)
    return np.array(colours, np.uint8)[index]


def put(image: Picture, x: float, y: float, colour: Colour) -> None:
    x, y = math.floor(x), math.floor(y)
    if 0 <= x < W and 0 <= y < H:
        image[y, x] = colour


def rect(image: Picture, x0: float, y0: float, x1: float, y1: float, colour: Colour) -> None:
    """Fill x0..x1, y0..y1, both ends included."""
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    x1, y1 = min(W - 1, int(x1)), min(H - 1, int(y1))
    if x0 <= x1 and y0 <= y1:
        image[y0 : y1 + 1, x0 : x1 + 1] = colour


def paint(image: Picture, mask: Mask, colour: Colour) -> None:
    image[mask] = colour


def line(image: Picture, x0: float, y0: float, x1: float, y1: float, colour: Colour) -> None:
    steps = int(max(abs(x1 - x0), abs(y1 - y0), 1))
    for step in range(steps + 1):
        x = round(x0 + (x1 - x0) * step / steps)
        y = round(y0 + (y1 - y0) * step / steps)
        put(image, x, y, colour)


def disc_mask(cx: float, cy: float, rx: float, ry: float | None = None) -> Mask:
    ry = rx if ry is None else ry
    return ((XX - cx) / rx) ** 2 + ((YY - cy) / ry) ** 2 <= 1


def polygon_mask(points: Sequence[tuple[float, float]]) -> Mask:
    layer = Image.new("1", (W, H))
    ImageDraw.Draw(layer).polygon(list(points), fill=1)
    return np.array(layer, bool)


def shifted(mask: Mask, dx: int, dy: int) -> Mask:
    moved = np.zeros_like(mask)
    source = mask[max(0, -dy) : H - max(0, dy), max(0, -dx) : W - max(0, dx)]
    moved[max(0, dy) : H - max(0, -dy), max(0, dx) : W - max(0, -dx)] = source
    return moved


def edge(mask: Mask, dx: int, dy: int) -> Mask:
    """Pixels of the mask whose neighbour at (dx, dy) is outside it."""
    return mask & ~shifted(mask, -dx, -dy)


def triangle_wave(value: np.ndarray | float) -> np.ndarray:
    """Triangle wave in -1..1 with period 1."""
    return 4 * np.abs((np.asarray(value) - 0.25) % 1 - 0.5) - 1


def sprite(
    image: Picture, x: float, y: float, rows: Sequence[str], colours: Mapping[str, Colour]
) -> None:
    """Stamp an ASCII sprite; '.' and ' ' are transparent."""
    for dy, row in enumerate(rows):
        for dx, char in enumerate(row):
            if char not in ". ":
                put(image, x + dx, y + dy, colours[char])
