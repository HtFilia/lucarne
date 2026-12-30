"""2:1 isometric drawing: x goes right-down, y goes left-down, z goes up."""

from collections.abc import Callable

from .canvas import Colour, Picture, put

type Paint = Colour | Callable[[int, int], Colour]


class Iso:
    def __init__(self, image: Picture, ox: int, oy: int) -> None:
        self.image, self.ox, self.oy = image, ox, oy

    def point(self, x: float, y: float, z: float = 0) -> tuple[int, int]:
        return self.ox + int(x) - int(y), self.oy + (int(x) + int(y)) // 2 - int(z)

    def dot(self, x: float, y: float, z: float, colour: Colour) -> None:
        put(self.image, *self.point(x, y, z), colour)

    def flat(self, x0: int, y0: int, w: int, d: int, z: int, colour: Paint) -> None:
        for x in range(x0, x0 + w):
            for y in range(y0, y0 + d):
                self.dot(x, y, z, colour(x, y) if callable(colour) else colour)

    def side_x(self, x: int, y0: int, d: int, z0: int, h: int, colour: Paint) -> None:
        """Face looking right (constant x)."""
        for y in range(y0, y0 + d):
            for z in range(z0, z0 + h):
                self.dot(x, y, z, colour(y - y0, z - z0) if callable(colour) else colour)

    def side_y(self, y: int, x0: int, w: int, z0: int, h: int, colour: Paint) -> None:
        """Face looking left (constant y)."""
        for x in range(x0, x0 + w):
            for z in range(z0, z0 + h):
                self.dot(x, y, z, colour(x - x0, z - z0) if callable(colour) else colour)

    def box(
        self, x: int, y: int, z: int, w: int, d: int, h: int, top: Paint, left: Paint, right: Paint
    ) -> None:
        self.side_y(y + d - 1, x, w, z, h, left)
        self.side_x(x + w - 1, y, d, z, h, right)
        self.flat(x, y, w, d, z + h - 1, top)
