"""The scenes there are, built in or imported, and their drawn loops."""

import io
import json
import logging
import re
import threading
from collections import OrderedDict
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

from .art import SCENES
from .art.canvas import H, Picture, W, rgb
from .art.overlay import clock_width
from .art.scene import ClockSpot, Loop, Scene
from .art.sky import Weather
from .settings import data_folder

log = logging.getLogger(__name__)

KEPT_LOOPS = 40
MAX_IMPORTED_FRAMES = 96
MAX_IMPORT_BYTES = 30_000_000


class Gallery:
    def __init__(self, folder: Path | None = None) -> None:
        self.folder = folder or data_folder() / "pictures"
        self._lock = threading.Lock()
        self._loops: OrderedDict[tuple[str, Weather], Loop] = OrderedDict()
        self._scenes = {scene.key: scene for scene in SCENES}
        for path in sorted(self.folder.glob("*.json")):
            try:
                self._add_imported(path.stem, json.loads(path.read_text("utf-8"))["name"])
            except (OSError, ValueError, KeyError) as error:
                log.warning("%s ignored: %s", path, error)

    @property
    def scenes(self) -> list[Scene]:
        return list(self._scenes.values())

    def __getitem__(self, key: str) -> Scene:
        return self._scenes[key]

    def __contains__(self, key: object) -> bool:
        return key in self._scenes

    @staticmethod
    def is_imported(key: str) -> bool:
        return key.startswith("my-")

    def _slot(self, key: str, weather: Weather) -> tuple[str, Weather]:
        return key, weather if self._scenes[key].follows_weather else Weather.CLEAR

    def is_drawn(self, key: str, weather: Weather) -> bool:
        return self._slot(key, weather) in self._loops

    def loop(self, key: str, weather: Weather) -> Loop:
        """The scene's frames, drawn on first use and kept while they're useful."""
        slot = self._slot(key, weather)
        with self._lock:
            if slot not in self._loops:
                self._loops[slot] = self._scenes[key].draw(slot[1])
            self._loops.move_to_end(slot)
            while len(self._loops) > KEPT_LOOPS:
                self._loops.popitem(last=False)
            return self._loops[slot]

    # --- Imported pictures ------------------------------------------------

    def _add_imported(self, key: str, name: str) -> Scene:
        path = self.folder / f"{key}.png"

        def draw(_: Weather) -> Loop:
            return _read(path)

        scene = Scene(
            key=key,
            name=name,
            about="Imported picture",
            draw=draw,
            clock=ClockSpot(W - clock_width("large") - 6, 7, rgb("#FBF1E4"), rgb("#1D1924")),
            lantern=(7, H - 13),
            follows_weather=False,
        )
        self._scenes[key] = scene
        return scene

    def add(self, name: str, data: bytes) -> Scene:
        """Import a picture or an animation; raises ValueError if it isn't one."""
        try:
            loop = fit(Image.open(io.BytesIO(data)))
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
            raise ValueError("this file isn't a picture that can be read") from error
        name = name.strip()[:60] or "Picture"
        stem = "my-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "picture")
        key, number = stem, 2
        while key in self._scenes:
            key, number = f"{stem}-{number}", number + 1
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / f"{key}.png").write_bytes(as_animation(loop))
        (self.folder / f"{key}.json").write_text(json.dumps({"name": name}), "utf-8")
        return self._add_imported(key, name)

    def remove(self, key: str) -> None:
        if not self.is_imported(key) or key not in self._scenes:
            raise KeyError(key)
        with self._lock:
            del self._scenes[key]
            self._loops.pop((key, Weather.CLEAR), None)
        for suffix in (".png", ".json"):
            (self.folder / f"{key}{suffix}").unlink(missing_ok=True)


def fit(source: Image.Image) -> Loop:
    """Fill the screen: small pixel art grows by whole pixels, the rest is cropped."""
    frames: list[Picture] = []
    times: list[float] = []
    count = getattr(source, "n_frames", 1)
    step = max(1, -(-count // MAX_IMPORTED_FRAMES))
    for index, frame in enumerate(ImageSequence.Iterator(source)):
        times.append(frame.info.get("duration") or 100)
        if index % step:
            continue
        picture = Image.new("RGB", frame.size, (16, 14, 20))
        layer = frame.convert("RGBA")
        picture.paste(layer, mask=layer.getchannel("A"))
        zoom = min(W // picture.width, H // picture.height)
        if zoom >= 1:
            grown = picture.resize(
                (picture.width * zoom, picture.height * zoom), Image.Resampling.NEAREST
            )
            screen = Image.new("RGB", (W, H), grown.getpixel((0, 0)))
            screen.paste(grown, ((W - grown.width) // 2, (H - grown.height) // 2))
        else:
            screen = ImageOps.fit(picture, (W, H), Image.Resampling.LANCZOS)
        frames.append(np.array(screen, np.uint8))
    # The device plays every frame for the same time, and needs about 100 ms.
    return Loop(frames, round(max(80.0, min(5000.0, sum(times) / len(times) * step))))


def as_animation(loop: Loop) -> bytes:
    """An animated PNG: lossless, and every browser plays it."""
    first, *others = [Image.fromarray(frame) for frame in loop.frames]
    out = io.BytesIO()
    first.save(
        out, "PNG", save_all=bool(others), append_images=others, duration=loop.ms, loop=0
    ) if others else first.save(out, "PNG")
    return out.getvalue()


def _read(path: Path) -> Loop:
    with Image.open(path) as image:
        frames = [np.array(f.convert("RGB"), np.uint8) for f in ImageSequence.Iterator(image)]
        return Loop(frames, round(image.info.get("duration") or 1000))
