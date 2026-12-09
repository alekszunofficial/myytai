#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/assets"
URL="${FFMPEG_URL:-https://github.com/BtbN/FFmpeg-Builds/releases/latest/download/ffmpeg-master-latest-linux64-gpl.tar.xz}"

mkdir -p "$DEST"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "Downloading FFmpeg from: $URL"
curl -fL --retry 3 --retry-delay 2 "$URL" -o "$TMP/ffmpeg.tar.xz"

tar -xJf "$TMP/ffmpeg.tar.xz" -C "$TMP"
BIN="$(find "$TMP" -type f -path '*/bin/ffmpeg' | head -n1)"
if [ -z "$BIN" ]; then
  echo "Could not find ffmpeg binary in archive" >&2
  exit 1
fi

install -m 0755 "$BIN" "$DEST/ffmpeg"
echo "Installed: $DEST/ffmpeg"
"$DEST/ffmpeg" -version | head -n1
