#!/usr/bin/env bash
# product-shots-image-gen — dependency installer.
#
# Detects Python 3 + pip, installs Pillow if it is not already importable,
# and checks that the DeepSpace CLI is installed and logged in. Idempotent -
# safe to re-run.
#
# Usage:
#   bash scripts/setup.sh

set -euo pipefail

# --- Python 3 ---
if ! command -v python3 > /dev/null 2>&1; then
    echo "ERROR: python3 not found in PATH. Install Python 3.9+ first." >&2
    exit 1
fi
PYV=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "[image-gen] python3 found: $PYV"

# --- Pillow ---
if python3 -c 'from PIL import Image' 2>/dev/null; then
    PILV=$(python3 -c 'from PIL import Image; print(Image.__version__)')
    echo "[image-gen] Pillow already installed: $PILV"
else
    echo "[image-gen] installing Pillow..."
    python3 -m pip install --quiet 'Pillow>=10.0'
fi

# --- DeepSpace CLI + login ---
if ! command -v deepspace > /dev/null 2>&1; then
    echo ""
    echo "WARNING: DeepSpace CLI not found. Install and log in once:"
    echo "    npm install -g deepspace"
    echo "    deepspace auth login"
elif ! deepspace auth whoami > /dev/null 2>&1; then
    echo ""
    echo "WARNING: DeepSpace CLI is not logged in. Run: deepspace auth login"
else
    echo "[image-gen] DeepSpace CLI logged in."
fi

echo ""
echo "[image-gen] setup complete."
