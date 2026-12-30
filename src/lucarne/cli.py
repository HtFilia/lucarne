"""The `lucarne` command: runs the app, or talks to the one that is running."""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from http.client import HTTPException
from typing import Any

# Everything heavier is imported on use: the Claude Code hooks run this often.
HOST, PORT = "127.0.0.1", 8717
EXAMPLES = """examples:
  lucarne run                   start the app (autostart does this at login)
  lucarne open                  open its web page
  lucarne show dusk-ridge       put a scene on the MiniToo
  lucarne next                  the next scene, like the joystick
  lucarne weather snow          see the scenes in the snow; `real` goes back
  lucarne claude working        light the Claude Code lantern
  lucarne autostart on          start at login
"""


class NotRunning(Exception):
    pass


def call(path: str, wish: dict[str, Any] | None = None, port: int = PORT) -> dict[str, Any]:
    """Ask the running app. Without a wish, just read its state."""
    data = None if wish is None else json.dumps(wish).encode()
    request = urllib.request.Request(f"http://{HOST}:{port}{path}", data)
    try:
        with urllib.request.urlopen(request, timeout=5) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        sys.exit(json.load(error).get("error", str(error)))
    except (OSError, HTTPException) as error:
        raise NotRunning from error


def stop() -> None:
    """Ask the running app to stop, and wait until it has."""
    call("/api/quit", {})
    for _ in range(50):
        time.sleep(0.2)
        try:
            call("/api/state")
        except NotRunning:
            return
    sys.exit("Lucarne is still running")


def describe(state: dict[str, Any]) -> str:
    status, settings = state["status"], state["settings"]
    names = {scene["key"]: scene["name"] for scene in state["scenes"]}
    place = settings["place"]["name"] if settings["place"] else "no town set"
    lines = [
        f"MiniToo  {'connected' if status['connected'] else status['problem'] or 'connecting'}",
        f"Scene    {names.get(status['scene'], status['scene'])}",
        f"Screen   {'on' if status['screen_on'] else 'off'}, brightness {settings['brightness']}%",
        f"Weather  {status['weather']} ({place})",
        f"Claude   {status['claude']}",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lucarne",
        description="Animated pixel-art scenes on a Divoom MiniToo.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    run = commands.add_parser("run", help="start the app")
    run.add_argument("--log-file", action="store_true", help="log to a file, for windowless runs")
    commands.add_parser("stop", help="stop the app, until the next login")
    commands.add_parser("open", help="open the web page")
    commands.add_parser("status", help="what the MiniToo is doing")
    commands.add_parser("list", help="the scenes")
    commands.add_parser("next", help="show the next scene")
    commands.add_parser("previous", help="show the previous scene")
    show = commands.add_parser("show", help="show a scene")
    show.add_argument("scene")
    weather = commands.add_parser("weather", help="try the scenes in a weather")
    weather.add_argument(
        "weather", choices=["real", "clear", "clouds", "fog", "rain", "snow", "storm"]
    )
    claude = commands.add_parser("claude", help="light the Claude Code lantern")
    claude.add_argument("state", choices=["working", "waiting", "done", "idle"])
    autostart = commands.add_parser("autostart", help="start at login")
    autostart.add_argument("switch", choices=["on", "off"])
    commands.add_parser("find", help="the address of the paired MiniToo")
    return parser


def hook_session() -> str:
    """Claude Code gives its hooks a JSON message with the session's id."""
    if sys.stdin is None or sys.stdin.isatty():
        return ""
    try:
        return str(json.load(sys.stdin).get("session_id", ""))
    except ValueError, AttributeError:
        return ""


def main() -> None:
    choice = build_parser().parse_args()
    if choice.command == "run":
        from .app import run

        run(choice.log_file)
    elif choice.command == "find":
        from .find import find_minitoo

        print(find_minitoo() or "no MiniToo is paired with this computer")
    elif choice.command == "autostart":
        from . import autostart

        print(autostart.turn_on() if choice.switch == "on" else autostart.turn_off())
    elif choice.command == "open":
        webbrowser.open(f"http://{HOST}:{PORT}/")
    else:
        try:
            _ask(choice)
        except NotRunning:
            if choice.command == "claude":
                return  # a hook must never get in Claude Code's way
            sys.exit("Lucarne isn't running: start it with `lucarne run`")


def _ask(choice: argparse.Namespace) -> None:
    match choice.command:
        case "stop":
            stop()
        case "status":
            print(describe(call("/api/state")))
        case "list":
            for scene in call("/api/state")["scenes"]:
                print(f"{scene['key']:<18} {scene['name']}{'  (hidden)' * scene['hidden']}")
        case "next" | "previous":
            state = call("/api/step", {"count": 1 if choice.command == "next" else -1})
            print(describe(state))
        case "show":
            print(describe(call("/api/show", {"scene": choice.scene})))
        case "weather":
            weather = None if choice.weather == "real" else choice.weather
            print(describe(call("/api/weather", {"weather": weather})))
        case "claude":
            call("/api/claude", {"session": hook_session(), "state": choice.state})
