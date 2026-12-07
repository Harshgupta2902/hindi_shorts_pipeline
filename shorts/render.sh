#!/usr/bin/env bash
# Usage: ./render.sh stories/story1.json [more.json ...]
# Adds the bundled ffmpeg and fribidi (Hindi text shaping) to PATH, then renders each story.
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../tools"
FF="$(ls -d "$TOOLS"/ffmpeg-*/bin 2>/dev/null | head -1)"
[ -n "$FF" ] || { echo "ffmpeg not found. Run ./setup.sh first."; exit 1; }
export PATH="$FF:$TOOLS/fribidi:$PATH"
cd "$HERE"
for s in "$@"; do python shorts.py "$s" || exit 1; done
