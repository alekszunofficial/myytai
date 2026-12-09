# Implementation Plan

## Goal
A single-click, cross-platform desktop app that downloads a YouTube video's
audio, converts it to MP3, and ships as a standalone executable with Python,
`yt-dlp`, and FFmpeg all bundled. Built with Python + Tkinter + PyInstaller
(`--onefile --windowed`).

## Build decisions
- **FFmpeg**: fetched by a build script into `assets/` (no large binaries in the
  repo, no runtime downloads for the user).
- **yt-dlp**: pinned and bundled at build time; updating it means rebuilding.
- **Platform order**: Linux first, then Windows (on a Windows host/VM;
  PyInstaller cannot cross-compile).
- **Python**: standard (non-free-threaded) CPython 3.12/3.13 for PyInstaller
  compatibility.

## Phase 0 — Prerequisites
1. Install a standard CPython 3.13 (via `asdf`) and create `.venv`.
2. `pip install yt-dlp pyinstaller`; pin exact versions in `requirements.txt`.

## Phase 1 — Scaffold
3. Project layout:
   - `app.py` — entry point + Tkinter GUI
   - `core.py` — download/convert logic (GUI-free, testable)
   - `assets/` — FFmpeg binary per target OS
   - `build/` — build + FFmpeg-fetch scripts
   - `tests/` — offline unit tests + download smoke test
   - `requirements.txt`, `README.md`, `.gitignore`

## Phase 2 — Core logic (offline-testable)
4. `locate_ffmpeg()` — pick `ffmpeg`/`ffmpeg.exe`, resolve via `sys._MEIPASS`.
5. `build_options()` — `FFmpegExtractAudio` postprocessor, `outtmpl`,
   `ffmpeg_location`, progress hooks.
6. `download()` — run yt-dlp, report progress, support cancellation.
7. Unit tests for option building and path resolution (no network).

## Phase 3 — GUI
8. Tkinter widgets: URL, output filename, output folder, status, progress bar,
   Download button.
9. Worker thread + `queue`/`.after` for thread-safe UI updates; disable the
   button while running; show errors in dialogs.

## Phase 4 — FFmpeg bundling
10. `build/fetch_ffmpeg.sh` (Linux) and `build/fetch_ffmpeg.ps1` (Windows)
    download a static FFmpeg into `assets/`.
11. Verify the bundled binary runs and is found at runtime.

## Phase 5 — Build
12. `build/build_linux.sh` / `build/build_windows.bat` using
    `--onefile --windowed --collect-all yt_dlp --add-binary`.
13. Smoke-test that each executable launches.

## Phase 6 — Validation & docs
14. `tests/test_download.sh` downloads a known URL and asserts an MP3 exists.
15. `README.md`: usage, rebuild steps, supplying a custom FFmpeg.

## Status
- App is named **Myytai**; Windows executable is `myytai.exe`.
- Phases 0-4 done: CPython 3.13 venv, scaffold, core + GUI, FFmpeg fetched.
- Phase 5 done for Linux: `dist/myytai` builds, launches, and passes `--selftest`.
- Phase 6 done: unit tests pass and the network download test produces an MP3.
- Windows build runs in GitHub Actions (`windows-latest`) and publishes
  `myytai.exe` to a GitHub Release on `v*` tags.

## Next immediate action
- Push `main` and tag `v1.0.0`; confirm the Actions build and Release artifact.
