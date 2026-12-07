#!/usr/bin/env bash
# One-time setup (Git Bash on Windows): installs Python packages and downloads portable ffmpeg into ../tools.
# fribidi (needed for Hindi text shaping in Pillow) is already committed in ../tools/fribidi.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../tools"

python -m pip install -r "$HERE/requirements.txt"

if ! ls -d "$TOOLS"/ffmpeg-*/bin >/dev/null 2>&1; then
  echo "Downloading ffmpeg (~115 MB)..."
  mkdir -p "$TOOLS"
  curl -L --fail -o "$TOOLS/ffmpeg.zip" https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip
  unzip -q -o "$TOOLS/ffmpeg.zip" -d "$TOOLS"
  rm "$TOOLS/ffmpeg.zip"
fi

FF="$(ls -d "$TOOLS"/ffmpeg-*/bin | head -1)"
export PATH="$FF:$TOOLS/fribidi:$PATH"
cd "$HERE" && python shorts.py --check
