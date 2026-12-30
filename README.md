# Lucarne

Animated pixel-art scenes on a [Divoom MiniToo](https://divoom.com/), straight
over Bluetooth. No Divoom app, no account, nothing sent to Divoom. Works on
Linux and Windows.

Twelve original 160×128 scenes, drawn by code, that follow the weather outside
and carry the time. The MiniToo's joystick changes scene, and a tiny lantern can
tell what Claude Code is doing.

## Install

You need [uv](https://docs.astral.sh/uv/), [just](https://just.systems/) and
Git.

1. Pair the MiniToo with the computer, like any Bluetooth speaker. It shows up
   as "Divoom MiniToo-Audio".
2. Then:

   ```sh
   git clone https://github.com/HtFilia/lucarne
   cd lucarne
   just install
   lucarne open     # on Windows, in a new terminal the first time
   ```

`just install` adds the `lucarne` command, starts it, and starts it again at
every login. After a `git pull`, run it again.

**Linux** needs a system Python 3.14 or newer at `/usr/bin/python3`: the Python
that uv downloads for Linux has no Bluetooth sockets. Set `UV_PYTHON` to use
another one. Tested on Fedora with KDE Plasma; needs systemd and BlueZ.

**Windows**: get the tools with
`winget install astral-sh.uv Casey.Just Git.Git`, then open a new terminal.

**Both on one computer**: Linux and Windows share the same Bluetooth address
but each makes its own pairing key, so the MiniToo may refuse one system after
it was paired with the other. If so, pair it again there, or
[copy one system's key to the other](https://wiki.archlinux.org/title/Bluetooth#Dual_boot_pairing).

## Use

- **Joystick up or down**: next or previous scene.
- **`lucarne open`**: the web page. Pick a scene, import a GIF or a picture, hide
  scenes from the joystick, choose a town for the weather, set the brightness,
  hours with the screen off, or a rotation.
- **`lucarne --help`**: the same from a terminal.

When the computer locks, the screen goes dark after 7 minutes. When it sleeps,
right away. When it shuts down, the MiniToo powers off, and only its own button
starts it again; the web page can make that "screen off" instead. Windows
doesn't tell a restart from a shutdown, so there a restart powers it off too.

The web page only answers to the computer it runs on. The only outside service
is [Open-Meteo](https://open-meteo.com/), and only once a town is chosen: it
gets the name you search for, then coordinates rounded to about 10 km.

### Claude Code lantern

`lucarne claude working|waiting|done|idle` lights a 5×7 pixel lantern in the
scene: amber while it works, blinking pink when it waits for you, green when
done. To drive it, add hooks to Claude Code's `settings.json`:

```json
{
  "hooks": {
    "UserPromptSubmit": [{ "hooks": [{ "type": "command", "command": "lucarne claude working" }] }],
    "PostToolUse": [{ "hooks": [{ "type": "command", "command": "lucarne claude working", "async": true }] }],
    "Notification": [{
      "matcher": "permission_prompt|elicitation_dialog|elicitation_url_dialog|agent_needs_input",
      "hooks": [{ "type": "command", "command": "lucarne claude waiting" }]
    }],
    "Stop": [{ "hooks": [{ "type": "command", "command": "lucarne claude done" }] }],
    "Interrupt": [{ "hooks": [{ "type": "command", "command": "lucarne claude idle" }] }],
    "SessionEnd": [{ "hooks": [{ "type": "command", "command": "lucarne claude idle" }] }]
  }
}
```

## How it talks to the MiniToo

`src/lucarne/protocol.py` holds the wire format, and `CLAUDE.md` what was learnt
about the device. Some commands freeze a MiniToo until a hard reset, so only a
short list of harmless ones can be sent at all. The firmware is never changed.

This project has nothing to do with Divoom. MIT licence, drawings included.
