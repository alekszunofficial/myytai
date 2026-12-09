# YouTube to MP3

A small cross-platform desktop app (Python + Tkinter) that downloads a YouTube
video's audio and saves it as an MP3. It ships as a single-click executable with
Python, `yt-dlp`, and FFmpeg bundled, so end users install nothing.

## Features

- Paste a URL, choose an output filename and folder, click **Download MP3**.
- Live progress bar and a Cancel button.
- FFmpeg and `yt-dlp` are bundled into the executable.
- Works offline after the executable is built (network is only needed to
  download the video itself).

## Requirements (for building only)

- Python 3.12 or 3.13 (standard, non-free-threaded build).
- Network access to `pip` and to the FFmpeg release mirror.
- PyInstaller cannot cross-compile: build the Windows `.exe` on Windows and the
  Linux binary on Linux.

## Build (Linux)

```bash
# One-time setup
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt

# Fetch FFmpeg into assets/ (skipped if already present)
./build/fetch_ffmpeg.sh

# Build the single-file executable
./build/build_linux.sh
# -> dist/YouTubeToMP3
```

## Build (Windows)

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
build\build_windows.bat
REM -> dist\YouTubeToMP3.exe
```

`build_windows.bat` fetches `assets\ffmpeg.exe` automatically if missing.

## Run from source

```bash
.venv/bin/python app.py
```

## FFmpeg

FFmpeg is not committed to the repo. The fetch scripts download a static build
from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) into `assets/`:

- Linux: `assets/ffmpeg`
- Windows: `assets/ffmpeg.exe`

To use a different build, set `FFMPEG_URL` when running the fetch script, or
place the binary in `assets/` yourself. At runtime `core.locate_ffmpeg()` prefers
the bundled copy, then falls back to `PATH`.

## Updating yt-dlp

`yt-dlp` is pinned in `requirements.txt` and bundled at build time. To update:

```bash
.venv/bin/python -m pip install -U yt-dlp
.venv/bin/python -m pip freeze | grep -i '^yt-dlp==' > requirements.txt
./build/build_linux.sh
```

A frozen one-file executable cannot self-update, so ship a new executable.

## Tests

Offline unit tests (no network):

```bash
.venv/bin/python -m unittest discover -s tests -t . -v
```

Network download test (creates a real MP3; may be blocked by YouTube in some
environments):

```bash
./tests/test_download.sh
# or: TEST_URL='https://youtu.be/...' ./tests/test_download.sh
```

## Project layout

```
app.py              Tkinter GUI and entry point
core.py             download/convert logic (GUI-free, testable)
assets/             FFmpeg binaries (fetched, git-ignored)
build/              FFmpeg fetch + PyInstaller build scripts
tests/              offline unit tests + network smoke test
plan.md             phased implementation plan
requirements.txt    pinned build dependencies
```
