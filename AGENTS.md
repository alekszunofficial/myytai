# AGENTS.md

## Project
**Myytai** is a small cross-platform Tkinter desktop app that downloads a YouTube
video's audio and saves it as MP3. The Windows release is a single self-contained
`myytai.exe` with Python, `yt-dlp`, and FFmpeg bundled (PyInstaller `--onefile
--windowed`). End users install nothing: they double-click the exe.

## Key files
- `app.py` — Tkinter GUI, entry point, and headless `--selftest` mode.
- `core.py` — GUI-free download/convert logic (FFmpeg lookup, timestamp parsing,
  yt-dlp options, range cutting, progress, cancellation). Keep it importable
  without Tk.
- `build/make_icon.py` — regenerates `assets/icon.ico`, `icon_preview.png`, and
  `icon_128.png` (needs Pillow; build-only). The icon files are bundled at build
  time and loaded via `core.resource_path()` for the title-bar icon and header.
- `build/fetch_ffmpeg.{sh,ps1}` — download static FFmpeg into `assets/`.
- `build/build_linux.sh`, `build/build_windows.bat` — PyInstaller builds.
- `.github/workflows/build-windows.yml` — cloud Windows build + Release.
- `tests/test_core.py` — offline unit tests; `tests/test_download.sh` — network test.

## Environment
- Dev/build host: Linux (WSL2). Python **3.13.18** via asdf; venv at `.venv/`.
- Install deps: `.venv/bin/python -m pip install -r requirements.txt`.
- FFmpeg is fetched, never committed: Linux `assets/ffmpeg`, Windows `assets/ffmpeg.exe`.
- Git remote: `https://github.com/alekszunofficial/myytai.git`, branch `main`.

## Commands
- Run from source: `.venv/bin/python app.py`
- Unit tests: `.venv/bin/python -m unittest discover -s tests -t . -v`
- Network download test: `./tests/test_download.sh` (override with `TEST_URL=...`)
- Headless health check: `.venv/bin/python app.py --selftest`
- Linux build: `./build/build_linux.sh` -> `dist/myytai`
- Regenerate icon: `.venv/bin/python -m pip install pillow && .venv/bin/python build/make_icon.py`

## Release process
The Windows exe is built in the cloud; it cannot be cross-compiled from Linux.
1. Commit changes on `main` and push.
2. `git tag -a vX.Y.Z -m "Myytai vX.Y.Z"` then `git push origin vX.Y.Z`.
3. The `build-windows` workflow builds, runs `myytai.exe --selftest`, uploads the
   artifact, and attaches `myytai.exe` to a GitHub Release.
4. Verify with `gh release view vX.Y.Z` and download-check the asset.

## Important constraints and gotchas
- **No cross-compilation:** PyInstaller must run on the target OS. Windows builds
  happen only in GitHub Actions (`windows-latest`).
- **yt-dlp updates:** it is pinned in `requirements.txt` and frozen into the exe;
  a frozen onefile cannot self-update. When downloads break, bump yt-dlp, push a
  new tag, and redistribute. Do not reintroduce `update_self()`.
- **FFmpeg location at runtime:** `core.locate_ffmpeg()` checks the bundled
  `assets/` copy via `sys._MEIPASS`, then `PATH`. The `.exe` extracts to a temp
  dir on each launch (slower first start).
- **Windows SmartScreen:** the exe is unsigned; first run may require
  "More info -> Run anyway". Documented in README and release notes.
- **Do not commit** `.venv/`, `dist/`, `build/pyinstaller/`, `assets/ffmpeg*`.
  `git status` should stay clean of generated binaries.
- **Runtime dependencies:** standard library + `yt-dlp` only. `tkinter` is used
  for the GUI; Pillow is only for icon generation, never import it at runtime.
- **Threading:** downloads run in a worker thread; update the Tk UI only through
  the `queue` + `after()` polling pattern in `app.py`.
- **Audio conversion:** rely on yt-dlp's `FFmpegExtractAudio` postprocessor
  (`core.build_options`), not manual subprocess calls. Song cutting uses
  yt-dlp's `download_ranges` (via `yt_dlp.utils.download_range_func`) with
  `force_keyframes_at_cuts`, which downloads only the requested section with
  FFmpeg. `core.download()` sets `FFmpegPostProcessor._ffmpeg_location` (a
  contextvar) because partial downloads ignore the `ffmpeg_location` option.
- **Filenames:** user output names are sanitized by `core.sanitize_name()` so the
  expected `.mp3` path matches what yt-dlp writes.

## Conventions
- Keep `core.py` free of GUI imports so it stays unit-testable.
- Keep the app name **Myytai** and exe name `myytai` / `myytai.exe`.
- Pin dependency versions in `requirements.txt`.
- The only tags that trigger releases are `v*`.
