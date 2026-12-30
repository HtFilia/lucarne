"""The scenes, in the order the joystick steps through them."""

from . import (
    alpenglow,
    balloons,
    dusk_ridge,
    hearth,
    last_train,
    lighthouse,
    night_pass,
    red_train,
    terrarium,
    tiny_chalet,
    tiny_homelab,
    window_cat,
)
from .scene import Scene

SCENES: list[Scene] = [
    dusk_ridge.SCENE,
    alpenglow.SCENE,
    night_pass.SCENE,
    lighthouse.SCENE,
    red_train.SCENE,
    balloons.SCENE,
    window_cat.SCENE,
    hearth.SCENE,
    tiny_homelab.SCENE,
    tiny_chalet.SCENE,
    last_train.SCENE,
    terrarium.SCENE,
]
