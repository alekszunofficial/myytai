# Myytai

A small desktop app that downloads a YouTube video's audio and saves it as an
MP3. It is packaged as a single-click Windows executable (`myytai.exe`) with
Python, `yt-dlp`, and FFmpeg bundled, so the person using it installs nothing.

## For recipients (no technical steps)

1. Download **`myytai.exe`**.
2. Double-click it.
3. Paste a YouTube URL, choose a filename and folder, click **Download MP3**.

There is no installation and no command line. On first launch Windows may show
**"Windows protected your PC"**: click **More info -> Run anyway**. Some
antivirus tools may also warn about unsigned executables; allow it once.

## How the Windows build is produced

Building is done in the cloud by GitHub Actions on `windows-latest`, so no
Windows machine is required.

### Release a new version

```bash
git tag v1.0.0
git push origin v1.0.0
```

Pushing a `v*` tag triggers `.github/workflows/build-windows.yml`, which:

1. creates a Python 3.13 virtualenv and installs `requirements.txt`,
2. runs `build/build_windows.bat` (fetches FFmpeg, runs PyInstaller),
3. runs `myytai.exe --selftest`,
4. uploads the artifact and attaches `myytai.exe` to the GitHub Release.

The download link is on the repository's **Releases** page.

You can also run the workflow manually from the **Actions** tab
(`workflow_dispatch`).

## Build locally

### Linux

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./build/fetch_ffmpeg.sh
./build/build_linux.sh        # -> dist/myytai
```

### Windows

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
build\build_windows.bat       # -> dist\myytai.exe
```

`build_windows.bat` fetches `assets\ffmpeg.exe` automatically if it is missing.

## Run from source

```bash
.venv/bin/python app.py
```

Headless health check (used by CI):

```bash
.venv/bin/python app.py --selftest
```

## FFmpeg

FFmpeg is not committed to the repo. The fetch scripts download a static build
from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) into `assets/`:

- Linux: `assets/ffmpeg`
- Windows: `assets/ffmpeg.exe`

To use a different build, set `FFMPEG_URL` when running the fetch script, or
place the binary in `assets/` yourself. At runtime `core.locate_ffmpeg()`
prefers the bundled copy, then falls back to `PATH`.

## Updating yt-dlp

`yt-dlp` is pinned in `requirements.txt` and bundled at build time. A frozen
one-file executable cannot self-update, so when downloads start failing:

```bash
.venv/bin/python -m pip install -U yt-dlp
.venv/bin/python -m pip freeze | grep -i '^yt-dlp==' > requirements.txt
git commit -am "Bump yt-dlp"
git tag v1.0.1
git push origin main --tags
```

A new `myytai.exe` is published automatically.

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
app.py                    Tkinter GUI, entry point, --selftest
core.py                   download/convert logic (GUI-free, testable)
assets/                   FFmpeg binaries (fetched) + app icon
build/                    FFmpeg fetch + PyInstaller build scripts
.github/workflows/        Windows cloud build
tests/                    offline unit tests + network smoke test
plan.md                   phased implementation plan
requirements.txt          pinned build dependencies
```
