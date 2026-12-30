# uv's own Python for Linux has no Bluetooth sockets: use Fedora's there.
export UV_PYTHON := env("UV_PYTHON", if os() == "linux" { "/usr/bin/python3" } else { "3.14" })

set windows-shell := ["powershell.exe", "-NoLogo", "-NoProfile", "-Command"]

# List the recipes
default:
    @just --list

# Run the app from the working tree
run *ARGS:
    uv run lucarne run {{ARGS}}

# Install the `lucarne` command and start it at every login
[unix]
install:
    -uv run lucarne stop
    uv tool install --reinstall --editable .
    "$(uv tool dir --bin)/lucarne" autostart on

# Install the `lucarne` command and start it at every login
[windows]
install:
    -uv run lucarne stop
    uv tool install --reinstall --editable .
    uv tool update-shell
    & "$(uv tool dir --bin)/lucarne.exe" autostart on

# Lint, format check and type check, for both systems
check:
    uv run ruff check
    uv run ruff format --check
    uv run pyrefly check --python-platform linux
    uv run pyrefly check --python-platform win32 src/lucarne/desk/windows.py src/lucarne/find.py src/lucarne/autostart.py scripts/smoke.py

# Draw every scene and play the app against a pretend MiniToo
smoke:
    uv run python scripts/smoke.py

# Apply lint fixes and formatting
fix:
    uv run ruff check --fix
    uv run ruff format
