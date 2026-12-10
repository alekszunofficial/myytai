#!/usr/bin/env python3
"""Tkinter desktop front-end for the YouTube -> MP3 downloader."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import core

POLL_MS = 100


class DownloaderApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Myytai \u2014 YouTube to MP3")
        self.minsize(560, 260)
        self.resizable(True, False)

        self.events: "queue.Queue[tuple]" = queue.Queue()
        self.cancel_event: threading.Event | None = None
        self.worker: threading.Thread | None = None

        self._build_ui()
        self.after(POLL_MS, self._poll_events)

    def _build_ui(self) -> None:
        pad = {"padx": 8, "pady": 6}
        self.columnconfigure(1, weight=1)

        ttk.Label(self, text="YouTube URL:").grid(row=0, column=0, sticky="e", **pad)
        self.url_entry = ttk.Entry(self, width=60)
        self.url_entry.grid(row=0, column=1, columnspan=2, sticky="ew", **pad)

        ttk.Label(self, text="Output filename:").grid(row=1, column=0, sticky="e", **pad)
        self.name_entry = ttk.Entry(self, width=60)
        self.name_entry.grid(row=1, column=1, columnspan=2, sticky="ew", **pad)

        ttk.Label(self, text="Output folder:").grid(row=2, column=0, sticky="e", **pad)
        self.dir_entry = ttk.Entry(self, width=60)
        self.dir_entry.insert(0, os.getcwd())
        self.dir_entry.grid(row=2, column=1, sticky="ew", **pad)
        ttk.Button(self, text="Browse\u2026", command=self._browse).grid(
            row=2, column=2, sticky="w", **pad
        )

        self.progress = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.progress.grid(row=4, column=0, columnspan=3, sticky="ew", **pad)

        self.cut_var = tk.BooleanVar(value=False)
        cut_frame = ttk.Frame(self)
        cut_frame.grid(row=3, column=0, columnspan=3, sticky="w", **pad)
        ttk.Checkbutton(
            cut_frame, text="Song cut", variable=self.cut_var, command=self._toggle_cut
        ).pack(side="left")
        ttk.Label(cut_frame, text="Start:").pack(side="left", padx=(12, 4))
        self.start_entry = ttk.Entry(cut_frame, width=10, state="disabled")
        self.start_entry.pack(side="left")
        ttk.Label(cut_frame, text="End:").pack(side="left", padx=(12, 4))
        self.end_entry = ttk.Entry(cut_frame, width=10, state="disabled")
        self.end_entry.pack(side="left")
        ttk.Label(cut_frame, text="(mm:ss or hh:mm:ss)").pack(side="left", padx=(8, 0))

        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status_var, foreground="#1a4f8a").grid(
            row=5, column=0, columnspan=3, sticky="w", **pad
        )

        buttons = ttk.Frame(self)
        buttons.grid(row=6, column=0, columnspan=3, pady=(0, 10))
        self.download_btn = ttk.Button(buttons, text="Download MP3", command=self._start)
        self.download_btn.pack(side="left", padx=6)
        self.cancel_btn = ttk.Button(
            buttons, text="Cancel", command=self._cancel, state="disabled"
        )
        self.cancel_btn.pack(side="left", padx=6)

        self.url_entry.focus_set()

    def _browse(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.dir_entry.get() or os.getcwd())
        if chosen:
            self.dir_entry.delete(0, tk.END)
            self.dir_entry.insert(0, chosen)

    def _toggle_cut(self) -> None:
        state = "normal" if self.cut_var.get() else "disabled"
        self.start_entry.configure(state=state)
        self.end_entry.configure(state=state)

    def _start(self) -> None:
        url = self.url_entry.get().strip()
        name = self.name_entry.get().strip()
        out_dir = self.dir_entry.get().strip() or os.getcwd()

        if not url:
            messagebox.showwarning("Input required", "Please enter a YouTube URL.")
            return
        if not name:
            messagebox.showwarning("Input required", "Please enter an output filename.")
            return

        start_time = None
        end_time = None
        if self.cut_var.get():
            try:
                start_time = core.parse_timestamp(self.start_entry.get())
                end_time = core.parse_timestamp(self.end_entry.get())
            except ValueError as exc:
                messagebox.showwarning("Invalid time", str(exc))
                return
            if start_time is None and end_time is None:
                messagebox.showwarning(
                    "Invalid time", "Enter a start and/or end time to cut."
                )
                return
            if (
                start_time is not None
                and end_time is not None
                and end_time <= start_time
            ):
                messagebox.showwarning(
                    "Invalid time", "End time must be after start time."
                )
                return

        self.progress.configure(mode="determinate", value=0)
        if self.cut_var.get():
            self._set_status("Downloading selected section\u2026")
        else:
            self._set_status("Starting\u2026")
        self.download_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")

        self.cancel_event = threading.Event()
        self.worker = threading.Thread(
            target=self._run_download,
            args=(url, name, out_dir, start_time, end_time),
            daemon=True,
        )
        self.worker.start()

    def _run_download(
        self,
        url: str,
        name: str,
        out_dir: str,
        start_time: float | None,
        end_time: float | None,
    ) -> None:
        def on_progress(event: dict) -> None:
            self.events.put(("progress", event))

        try:
            path = core.download(
                url,
                name,
                out_dir,
                progress_cb=on_progress,
                cancel_event=self.cancel_event,
                start_time=start_time,
                end_time=end_time,
            )
        except Exception as exc:  # noqa: BLE001 - report any failure to the UI
            self.events.put(("error", str(exc)))
        else:
            if path is None:
                self.events.put(("cancelled", None))
            else:
                self.events.put(("done", path))

    def _cancel(self) -> None:
        if self.cancel_event is not None:
            self.cancel_event.set()
        self.cancel_btn.configure(state="disabled")
        self._set_status("Cancelling\u2026")

    def _poll_events(self) -> None:
        try:
            while True:
                kind, payload = self.events.get_nowait()
                self._handle_event(kind, payload)
        except queue.Empty:
            pass
        self.after(POLL_MS, self._poll_events)

    def _handle_event(self, kind: str, payload) -> None:
        if kind == "progress":
            self._handle_progress(payload)
        elif kind == "done":
            self.progress.configure(value=100)
            self._finish()
            self._set_status(f"Saved: {payload}")
            messagebox.showinfo("Download complete", f"Saved MP3 to:\n{payload}")
        elif kind == "error":
            self._finish()
            self._set_status("Error")
            messagebox.showerror("Download failed", payload)
        elif kind == "cancelled":
            self._finish()
            self.progress.configure(value=0)
            self._set_status("Cancelled")

    def _handle_progress(self, event: dict) -> None:
        status = event.get("status")
        if status == "downloading":
            pct = core.progress_percent(event)
            if pct is not None:
                self.progress.configure(value=pct)
                self._set_status(f"Downloading\u2026 {pct}%")
            else:
                self._set_status("Downloading\u2026")
        elif status == "finished":
            self.progress.configure(value=100)
            self._set_status("Converting to MP3\u2026")

    def _finish(self) -> None:
        self.download_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        self.cancel_event = None
        self.worker = None

    def _set_status(self, message: str) -> None:
        self.status_var.set(message)


def _safe_print(message: str) -> None:
    stream = sys.stdout or sys.stderr
    if stream is not None:
        try:
            print(message, file=stream)
        except Exception:
            pass


def selftest() -> int:
    """Headless check used by CI to validate a frozen build."""
    try:
        import yt_dlp

        ffmpeg = core.locate_ffmpeg()
        result = subprocess.run(
            [ffmpeg, "-version"], capture_output=True, text=True, timeout=20
        )
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg exited with {result.returncode}")
    except Exception as exc:  # noqa: BLE001 - selftest reports any failure
        _safe_print(f"selftest failed: {exc}")
        return 1

    _safe_print(f"Python {sys.version.split()[0]}")
    _safe_print(f"yt-dlp {yt_dlp.version.__version__}")
    _safe_print(f"FFmpeg {ffmpeg}")
    _safe_print("selftest OK")
    return 0


def main(argv=None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        raise SystemExit(selftest())
    DownloaderApp().mainloop()


if __name__ == "__main__":
    main()
