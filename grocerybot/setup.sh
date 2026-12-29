#!/bin/sh
# Optional isolated environment. The bot itself uses only the standard library.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python=${PYTHON:-python3}
"$python" -c 'import sys; sys.exit("Python 3.9 or newer is required") if sys.version_info < (3, 9) else None'
"$python" -m venv "$root/.venv"
"$root/.venv/bin/python" -m unittest discover -s "$root" -p 'test_*.py'
printf 'Setup complete. Bot command: "%s" -u "%s"\n' "$root/.venv/bin/python" "$root/bot.py"
