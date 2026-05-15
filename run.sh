#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="$DIR/.venv"
BIN="$HOME/.local/bin"
REQ_STAMP="$VENV/.requirements.sha256"
LOCK_ID="$(printf '%s' "$DIR" | sha256sum | awk '{print $1}')"
LOCK_FILE="${TMPDIR:-/tmp}/screen_contrast_${LOCK_ID}.lock"

exec 9>"$LOCK_FILE"
flock 9

if [[ -f "$VENV/bin/activate" ]] && ! "$VENV/bin/python" - <<'PY' >/dev/null 2>&1
import sys
print(sys.executable)
PY
then
    echo "Recreating broken virtual environment..."
    rm -rf "$VENV"
fi

if [[ ! -f "$VENV/bin/activate" ]]; then
    echo "Creating virtual environment..."
    python3 -m venv "$VENV"

    mkdir -p "$BIN"
    cat > "$BIN/enhance" << EOF
#!/usr/bin/env bash
exec "$VENV/bin/python" -m enhance "\$@"
EOF
    chmod +x "$BIN/enhance"

    echo "Done. 'enhance' installed to $BIN."
    if [[ ":$PATH:" != *":$BIN:"* ]]; then
        echo "Add to shell config: export PATH=\"\$HOME/.local/bin:\$PATH\""
    fi
fi

REQ_HASH="$(sha256sum "$DIR/requirements.txt" | awk '{print $1}')"
if ! "$VENV/bin/python" - <<'PY' >/dev/null 2>&1
import cv2
import fitz
import mss
import numpy
import PIL
import pygame
import Xlib
PY
then
    NEED_INSTALL=1
else
    NEED_INSTALL=0
fi

if [[ ! -f "$REQ_STAMP" ]] || [[ "$(cat "$REQ_STAMP")" != "$REQ_HASH" ]] || [[ "$NEED_INSTALL" == 1 ]]; then
    echo "Installing Python requirements..."
    if grep -Eq '^[[:space:]]*opencv-python-headless([[:space:]<>=!~]|$)' "$DIR/requirements.txt"; then
        "$VENV/bin/python" -m pip uninstall -y -q opencv-python >/dev/null 2>&1 || true
    fi
    "$VENV/bin/python" -m pip install -q -r "$DIR/requirements.txt"
    printf '%s\n' "$REQ_HASH" > "$REQ_STAMP"
fi

flock -u 9

source "$VENV/bin/activate"
export PYGAME_HIDE_SUPPORT_PROMPT=1
python -m enhance "$@"
