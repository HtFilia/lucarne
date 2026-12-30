"""The scenes, in the order the joystick steps through them."""

from . import dusk_ridge
from .scene import Scene

SCENES: list[Scene] = [module.SCENE for module in (dusk_ridge,)]
