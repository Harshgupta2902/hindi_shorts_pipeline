#!/usr/bin/env bash
# Usage: ./auto.sh stories/story1.json [more.json ...]
# For each story: render video -> make thumbnails -> upload to YouTube as private.
# Optional: PUBLISH_AT="2025-01-01T13:00:00+05:30" ./auto.sh stories/story1.json   (schedules instead of leaving private)
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../tools"
FF="$(ls -d "$TOOLS"/ffmpeg-*/bin 2>/dev/null | head -1)"
[ -n "$FF" ] || { echo "ffmpeg not found. Run ./setup.sh first."; exit 1; }
export PATH="$FF:$TOOLS/fribidi:$PATH"
cd "$HERE"
for s in "$@"; do
  python shorts.py "$s" || exit 1
  python thumbs.py "$s" || exit 1
  python upload.py "$s" ${PUBLISH_AT:+--publish-at "$PUBLISH_AT"} || exit 1
done
