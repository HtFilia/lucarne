"""What the app adds to a scene: the time, and what Claude Code is doing."""

import math
from datetime import datetime
from enum import StrEnum

from .canvas import TAU, Colour, Picture, put, ramp, rect
from .scene import ClockSpot, Loop, Scene

# Numerals drawn for this screen: 7x11 with two-pixel stems.
LARGE = {
    "0": [".#####.", "##...##", "##...##", "##...##", "##...##", "##...##",
          "##...##", "##...##", "##...##", "##...##", ".#####."],
    "1": ["..##...", ".###...", "####...", "..##...", "..##...", "..##...",
          "..##...", "..##...", "..##...", "..##...", "######."],
    "2": [".#####.", "##...##", ".....##", ".....##", "....##.", "...##..",
          "..##...", ".##....", "##.....", "##.....", "#######"],
    "3": [".#####.", "##...##", ".....##", ".....##", ".....##", "..####.",
          ".....##", ".....##", ".....##", "##...##", ".#####."],
    "4": ["....##.", "...###.", "..####.", ".##.##.", "##..##.", "##..##.",
          "#######", "....##.", "....##.", "....##.", "....##."],
    "5": ["#######", "##.....", "##.....", "##.....", "######.", ".....##",
          ".....##", ".....##", ".....##", "##...##", ".#####."],
    "6": ["..####.", ".##....", "##.....", "##.....", "######.", "##...##",
          "##...##", "##...##", "##...##", "##...##", ".#####."],
    "7": ["#######", ".....##", ".....##", "....##.", "....##.", "...##..",
          "...##..", "..##...", "..##...", ".##....", ".##...."],
    "8": [".#####.", "##...##", "##...##", "##...##", "##...##", ".#####.",
          "##...##", "##...##", "##...##", "##...##", ".#####."],
    "9": [".#####.", "##...##", "##...##", "##...##", "##...##", "##...##",
          ".######", ".....##", ".....##", "....##.", ".####.."],
    ":": ["..", "..", "..", "##", "##", "..", "..", "##", "##", "..", ".."],
}  # fmt: skip
SMALL = {
    "0": ["###", "#.#", "#.#", "#.#", "###"],
    "1": [".#.", "##.", ".#.", ".#.", "###"],
    "2": ["###", "..#", "###", "#..", "###"],
    "3": ["###", "..#", ".##", "..#", "###"],
    "4": ["#.#", "#.#", "###", "..#", "..#"],
    "5": ["###", "#..", "###", "..#", "###"],
    "6": ["###", "#..", "###", "#.#", "###"],
    "7": ["###", "..#", "..#", ".#.", ".#."],
    "8": ["###", "#.#", "###", "#.#", "###"],
    "9": ["###", "#.#", "###", "..#", "###"],
    ":": [".", "#", ".", "#", "."],
}
FONTS = {"large": (LARGE, 2), "small": (SMALL, 1)}


class Claude(StrEnum):
    """What Claude Code is up to, most urgent first."""

    WAITING = "waiting"
    WORKING = "working"
    DONE = "done"
    IDLE = "idle"


def clock_width(size: str) -> int:
    font, gap = FONTS[size]
    return sum(len(font[char][0]) + gap for char in "00:00") - gap


def draw_clock(image: Picture, spot: ClockSpot, text: str, colon: bool) -> None:
    font, gap = FONTS[spot.size]
    for offset, colour in ((1, spot.shadow), (0, spot.colour)):
        if colour is None:
            continue
        x = spot.x
        for char in text:
            if char != ":" or colon:
                _glyph(image, x + offset, spot.y + offset, font[char], colour)
            x += len(font[char][0]) + gap


def _glyph(image: Picture, x: int, y: int, rows: list[str], colour: Colour) -> None:
    for dy, row in enumerate(rows):
        for dx, cell in enumerate(row):
            if cell == "#":
                put(image, x + dx, y + dy, colour)


GLOWS = {
    Claude.WORKING: ramp("#B9763F", "#F2B66D", "#FCE8BC"),
    Claude.WAITING: ramp("#A84F6B", "#F08FB4", "#FFE0EA"),
    Claude.DONE: ramp("#4F8A66", "#8FE0A4", "#E4FBE6"),
}


def draw_lantern(image: Picture, x: int, y: int, state: Claude, p: float) -> None:
    """A 5x7 lantern: amber breathes while Claude works, pink blinks when it
    needs you, green rests once it's done. Not there at all when idle."""
    if state is Claude.IDLE:
        return
    low, body, light = GLOWS[state]
    if state is Claude.WORKING:
        bright = math.sin(TAU * 2 * p) > -0.3
    elif state is Claude.WAITING:
        bright = (p * 6) % 1 < 0.6
    else:
        bright = True
    metal, dark = ramp("#4A3B46", "#1D1924")
    rect(image, x - 1, y + 1, x + 5, y + 7, dark)
    rect(image, x + 1, y, x + 3, y, metal)
    rect(image, x, y + 1, x + 4, y + 1, metal)
    rect(image, x, y + 2, x + 4, y + 5, body if bright else low)
    rect(image, x + 1, y + 3, x + 3, y + 4, light if bright else body)
    rect(image, x, y + 6, x + 4, y + 6, metal)


def compose(scene: Scene, loop: Loop, now: datetime | None, claude: Claude) -> Loop:
    """The loop with the time and the lantern on it. The original is untouched."""
    count = len(loop.frames)
    # A whole number of blinks, so that the loop stays seamless.
    blinks = max(1, round(count * loop.ms / 2000))
    frames = []
    for t, frame in enumerate(loop.frames):
        image = frame.copy()
        p = t / count
        if now is not None:
            draw_clock(image, scene.clock, f"{now:%H:%M}", (p * blinks) % 1 < 0.5)
        draw_lantern(image, *scene.lantern, claude, p)
        frames.append(image)
    return Loop(frames, loop.ms)
