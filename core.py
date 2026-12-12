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
from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor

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


def parse_timestamp(text: str) -> Optional[float]:
    """Parse a user-entered time into seconds.

    Accepts ``SS``, ``MM:SS``, or ``HH:MM:SS`` (fractional seconds allowed).
    Returns ``None`` for blank input and raises ``ValueError`` for bad input.
    """
    value = (text or "").strip()
    if not value:
        return None

    parts = value.split(":")
    if len(parts) > 3:
        raise ValueError(
            f"Invalid time {text!r}: use SS, MM:SS, or HH:MM:SS."
        )
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        raise ValueError(
            f"Invalid time {text!r}: use SS, MM:SS, or HH:MM:SS."
        ) from None

    if any(number < 0 for number in numbers):
        raise ValueError(f"Invalid time {text!r}: values cannot be negative.")
    if any(number >= 60 for number in numbers[1:]):
        raise ValueError(
            f"Invalid time {text!r}: minutes and seconds must be below 60."
        )

    seconds = 0.0
    for number in numbers:
        seconds = seconds * 60 + number
    return seconds


def format_timestamp(seconds: Optional[float]) -> str:
    """Format a duration in seconds as ``HH:MM:SS`` for display.

    ``None``, negative, and non-finite values are treated as zero.
    """
    try:
        total = int(float(seconds))  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        total = 0
    if total < 0:
        total = 0
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def fetch_duration(url: str) -> Optional[float]:
    """Look up a video's length in seconds without downloading it.

    Returns ``None`` when the metadata has no duration. Network or extraction
    errors propagate to the caller so the UI can report them.
    """
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "skip_download": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        return None
    if "entries" in info:
        entries = info.get("entries") or []
        info = entries[0] if entries else None
        if not info:
            return None
    duration = info.get("duration")
    return float(duration) if duration is not None else None


def _cut_range(
    start_time: Optional[float], end_time: Optional[float]
) -> Optional[tuple[float, float]]:
    """Validate and normalize a requested cut into a ``(start, end)`` range."""
    if start_time is None and end_time is None:
        return None
    start = 0.0 if start_time is None else float(start_time)
    end = float("inf") if end_time is None else float(end_time)
    if start < 0 or (end_time is not None and end < 0):
        raise ValueError("Start and end times cannot be negative.")
    if end_time is not None and end <= start:
        raise ValueError("End time must be after start time.")
    return start, end


def build_options(
    out_name: str,
    output_dir: str,
    ffmpeg_path: str,
    progress_hook: Optional[Callable[[dict], None]] = None,
    start_time: Optional[float] = None,
    end_time: Optional[float] = None,
) -> dict:
    """Build the yt-dlp options dict for downloading audio as MP3.

    When ``start_time`` or ``end_time`` is given, only that section of the
    audio is downloaded (via FFmpeg) before being converted to MP3.
    """
    stem = sanitize_name(out_name)
    cut = _cut_range(start_time, end_time)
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
                "preferredquality": "320",
            }
        ],
    }
    if cut is not None:
        opts["download_ranges"] = yt_dlp.utils.download_range_func(None, [cut])
        # Re-encode at the cut points so the start time is precise; the default
        # stream-copy path only cuts on keyframes and can ignore the start.
        opts["force_keyframes_at_cuts"] = True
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
    start_time: Optional[float] = None,
    end_time: Optional[float] = None,
) -> Optional[str]:
    """Download ``url`` as MP3. Returns the output path, or None if cancelled.

    ``start_time``/``end_time`` (in seconds) optionally trim the audio; a blank
    end time downloads to the end of the song.
    """
    output_dir = os.path.abspath(output_dir or ".")
    os.makedirs(output_dir, exist_ok=True)
    ffmpeg = ffmpeg_path or locate_ffmpeg()
    final_path = expected_output_path(out_name, output_dir)

    def hook(event: dict) -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise yt_dlp.utils.DownloadCancelled("Cancelled by user")
        if progress_cb is not None:
            progress_cb(event)

    opts = build_options(
        out_name,
        output_dir,
        ffmpeg,
        progress_hook=hook,
        start_time=start_time,
        end_time=end_time,
    )

    try:
        # Section downloads (and postprocessing) look up FFmpeg through this
        # context variable rather than the ``ffmpeg_location`` option, mirroring
        # how the yt-dlp CLI makes the binary discoverable.
        token = FFmpegPostProcessor._ffmpeg_location.set(
            os.path.dirname(ffmpeg) or ffmpeg
        )
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        finally:
            FFmpegPostProcessor._ffmpeg_location.reset(token)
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
