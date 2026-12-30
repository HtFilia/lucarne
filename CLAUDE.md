# Lucarne

Shows animated pixel-art scenes on the user's Divoom MiniToo from Fedora and
Windows (dual boot), without the Divoom app.

- Status: POC. No unit tests until the user validates it; `just smoke` is the
  one check that runs, because CI is the only Windows available here.
- Stack: Python ≥ 3.14 (standard-library zstd), uv, numpy, Pillow, jeepney
  (Linux only); one plain HTML page, no framework.
- Commands: `just run`, `just install`, `just check`, `just smoke`, `just fix`.
- Git: a branch per change, Conventional Commits, merge after green CI (Ubuntu
  and Windows).
- Public repository: no device address, host name or personal detail in it.

## Map

- `protocol.py` wire format and the list of allowed commands; `link.py` one
  connection; `player.py` the thread that decides what is shown.
- `art/`: one module per scene over `canvas.py` (dithering, ramps), `sky.py`
  (weather), `land.py`, `iso.py`; `overlay.py` adds the time and the lantern.
- `desk/` lock, sleep and shutdown per system; `find.py` the paired device;
  `autostart.py` systemd user service or the registry's Run key.
- `web.py` + `page.html` on 127.0.0.1:8717; `cli.py` talks to it.

## A new scene

`draw(weather) -> Loop` returns 1 to 255 frames that loop without a jump: every
motion is a function of `t / n` with whole periods. Keep limited colour ramps,
ordered dithering and the light of the hour; leave a calm place for the clock and
for the lantern. The largest drawing must stay under 200 KB (about 4 s to send).
Add it to `SCENES`, look at all six weathers, run `just smoke`.

## The device (tested on hardware, December 2026)

- Bluetooth Classic, RFCOMM channel 1. Frame `01 | len+3 u16LE | op | body |
  sum u16LE | 02`; replies start with `04 <op> 55`. JSON goes in opcode `01`.
- Live picture `8B`: announce, wait for ready, 256-byte chunks, resend on
  request, `BD 55 13 01` when done. Payload `25`: raw RGB frames in one zstd
  stream, **window 128 KiB at most** (a larger one shows black). About 45 KB/s.
- **Never send** `40`, `A3`, `A4`, `AD`, `AE` (frozen until a 15 s hard reset)
  or `3C`, `C0` (reboot). `protocol.py` refuses everything not on its list.
- Screen `BD 2F 00/01`; it stays dark after a disconnect. `FB` powers it off.
- Joystick: only up and down do something, stepping through the list set with
  `Channel/DeviceGetMyClock`. On a face it doesn't have, the device asks for it
  (`BD 2A <id>`), up to three times in 0.6 s. That is the only sign of a push,
  so the app lists seven faces that don't exist and answers with a live picture.
- Faces stored in the device switch faster but send no sign, so the app would
  not know which one is on. No way to delete a stored face is known.
- It didn't answer the brightness query, so the app only sets brightness.

## Decisions

- 2026-12-30: name `lucarne`, public repository, MIT.
- 2026-12-30: original firmware kept; no drawing editor (the user doesn't draw);
  no use from a phone.
- 2026-12-30: Dusk Ridge is the main scene and stays on; no rotation by default.
  Scenes change with the joystick, so without touching the computer.
- 2026-12-30: weather shows only as subtle variants of the drawings. Without a
  town, each scene has its own weather.
- 2026-12-30: the time is part of the scene. The Claude Code status is a 5×7
  pixel lantern, because it must not cover the art.
- 2026-12-30: locked: 7 more minutes (the user asked for 5 to 10), then dark.
  Shutdown: the MiniToo powers off right away; it runs on its battery.
- 2026-12-30: no music. Not used as a speaker, only soft chimes at special
  events (not built yet).
- Later: hosting on the user's always-on server, once it exists.
