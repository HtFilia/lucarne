"""The scenes, in the order the joystick steps through them."""

from . import dusk_ridge, last_train, terrarium, tiny_homelab, window_cat
from .scene import Scene

SCENES: list[Scene] = [
    dusk_ridge.SCENE,
    window_cat.SCENE,
    tiny_homelab.SCENE,
    last_train.SCENE,
    terrarium.SCENE,
]
