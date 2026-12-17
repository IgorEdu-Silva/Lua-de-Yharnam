#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then
    exec .venv/bin/python -B editor.py "$@"
fi
exec python3 -B editor.py "$@"
