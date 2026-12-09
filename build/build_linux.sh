#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
  echo "Python interpreter not found: $PYTHON" >&2
  echo "Create the venv and install requirements.txt first." >&2
  exit 1
fi

if [ ! -x assets/ffmpeg ]; then
  echo "Fetching FFmpeg..."
  ./build/fetch_ffmpeg.sh
fi

"$PYTHON" -m PyInstaller \
  --noconfirm --clean \
  --onefile --windowed \
  --name YouTubeToMP3 \
  --collect-all yt_dlp \
  --add-binary "$ROOT/assets/ffmpeg:assets" \
  --distpath dist \
  --workpath build/pyinstaller \
  --specpath build/pyinstaller \
  app.py

echo "Built: $ROOT/dist/YouTubeToMP3"
