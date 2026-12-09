#!/usr/bin/env python3
"""Core download logic for the YouTube -> MP3 app.

This module has no GUI dependencies so it can be unit-tested directly.
"""

from __future__ import annotations

import os
import re
import sys
from typing import Callable, Optional

import yt_dlp

FFMPEG_NAME = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
INVALID_NAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class FFmpegNotFoundError(FileNotFoundError):
    """Raised when no usable FFmpeg binary can be located."""


def resource_path(relative_path: str) -> str:
    """Absolute path to a bundled resource (works under PyInstaller)."""
    if getattr(sys, "frozen", False):
        base_path = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    else:
        base_path = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(base_path, relative_path)


def locate_ffmpeg() -> str:
    """Return the path to a usable FFmpeg binary.

    Prefers the copy bundled in ``assets/`` (or beside the frozen executable),
    then falls back to one found on ``PATH``.
    """
    candidates = [
        resource_path(os.path.join("assets", FFMPEG_NAME)),
        resource_path(FFMPEG_NAME),
    ]
    for candidate in candidates:
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate

    from shutil import which

    on_path = which(FFMPEG_NAME)
    if on_path:
        return on_path

    raise FFmpegNotFoundError(
        f"FFmpeg binary '{FFMPEG_NAME}' not found. "
        "Place it in the assets/ folder or install it on PATH."
    )


def sanitize_name(name: str) -> str:
    """Turn user input into a safe, single-component filename stem."""
    stem = os.path.basename(name.strip())
    stem = INVALID_NAME_CHARS.sub("_", stem).strip()
    if stem.lower().endswith(".mp3"):
        stem = stem[:-4]
    stem = stem.strip(" .")
    return stem or "download"


def build_options(
    out_name: str,
    output_dir: str,
    ffmpeg_path: str,
    progress_hook: Optional[Callable[[dict], None]] = None,
) -> dict:
    """Build the yt-dlp options dict for downloading audio as MP3."""
    stem = sanitize_name(out_name)
    opts: dict = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(os.path.abspath(output_dir), stem + ".%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "overwrites": True,
        "ffmpeg_location": os.path.dirname(ffmpeg_path) or ffmpeg_path,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
    }
    if progress_hook is not None:
        opts["progress_hooks"] = [progress_hook]
    return opts


def progress_percent(event: dict) -> Optional[int]:
    """Return download percentage from a yt-dlp progress event, if known."""
    total = event.get("total_bytes") or event.get("total_bytes_estimate")
    downloaded = event.get("downloaded_bytes")
    if not total or downloaded is None:
        return None
    return max(0, min(100, int(downloaded * 100 / total)))


def expected_output_path(out_name: str, output_dir: str) -> str:
    return os.path.join(os.path.abspath(output_dir), sanitize_name(out_name) + ".mp3")


def download(
    url: str,
    out_name: str,
    output_dir: str,
    ffmpeg_path: Optional[str] = None,
    progress_cb: Optional[Callable[[dict], None]] = None,
    cancel_event=None,
) -> Optional[str]:
    """Download ``url`` as MP3. Returns the output path, or None if cancelled."""
    output_dir = os.path.abspath(output_dir or ".")
    os.makedirs(output_dir, exist_ok=True)
    ffmpeg = ffmpeg_path or locate_ffmpeg()
    final_path = expected_output_path(out_name, output_dir)

    def hook(event: dict) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise yt_dlp.utils.DownloadCancelled("Cancelled by user")
        if progress_cb is not None:
            progress_cb(event)

    opts = build_options(out_name, output_dir, ffmpeg, progress_hook=hook)

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])
    except yt_dlp.utils.DownloadError:
        if cancel_event is not None and cancel_event.is_set():
            return None
        raise

    if os.path.isfile(final_path):
        return final_path
    # Postprocessing may normalize the name slightly; fall back to a glob.
    stem = sanitize_name(out_name)
    for entry in sorted(os.listdir(output_dir)):
        if entry == stem + ".mp3" or (entry.startswith(stem) and entry.endswith(".mp3")):
            return os.path.join(output_dir, entry)
    return final_path
