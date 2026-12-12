#!/usr/bin/env python3
"""Tkinter desktop front-end for the YouTube -> MP3 downloader."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

import core

POLL_MS = 100

BG = "#000000"
FIELD = "#0d1728"
BORDER = "#1e3a5f"
TEXT = "#e8f4ff"
MUTED = "#8fb3d9"
ACCENT = "#35d0ff"
BLUE = "#1e6bff"
HEADER_HEIGHT = 190


class DownloaderApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Myytai")
        self.configure(bg=BG)
        self.minsize(620, 500)
        self.resizable(True, False)

        self.events: "queue.Queue[tuple]" = queue.Queue()
        self.cancel_event: threading.Event | None = None
        self.worker: threading.Thread | None = None

        self._duration: float | None = None
        self._duration_url: str | None = None
        self._duration_gen = 0
        self._timeline_start = 0.0
        self._timeline_end = 0.0
        self._drag_handle: str | None = None

        self._logo_photo: tk.PhotoImage | None = None
        self._font_family = "TkDefaultFont"
        self._configure_style()
        self._set_window_icon()
        self._build_ui()
        self.after(POLL_MS, self._poll_events)

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        families = set(tkfont.families(self))
        for family in (
            "Segoe UI",
            "DejaVu Sans",
            "Noto Sans",
            "Liberation Sans",
            "Helvetica",
            "Arial",
        ):
            if family in families:
                self._font_family = family
                break
        else:
            self._font_family = tkfont.nametofont("TkDefaultFont").actual("family")

        family = self._font_family
        base = (family, 10)
        style.configure(".", background=BG, foreground=TEXT, font=base)
        style.configure("TFrame", background=BG)
        style.configure("TLabel", background=BG, foreground=TEXT, font=base)
        style.configure(
            "Muted.TLabel", background=BG, foreground=MUTED, font=(family, 9)
        )
        style.configure(
            "Status.TLabel", background=BG, foreground=ACCENT, font=(family, 9)
        )

        style.configure(
            "TEntry",
            fieldbackground=FIELD,
            foreground=TEXT,
            insertcolor=ACCENT,
            bordercolor=BORDER,
            lightcolor=BORDER,
            darkcolor=BORDER,
            background=FIELD,
            padding=4,
        )
        style.map(
            "TEntry",
            bordercolor=[("focus", ACCENT)],
            lightcolor=[("focus", ACCENT)],
            darkcolor=[("focus", ACCENT)],
            fieldbackground=[("disabled", "#070c14")],
            foreground=[("disabled", MUTED)],
        )

        style.configure(
            "TCheckbutton",
            background=BG,
            foreground=TEXT,
            font=base,
            indicatorbackground=FIELD,
            indicatorforeground=ACCENT,
            focuscolor=ACCENT,
        )
        style.map(
            "TCheckbutton",
            background=[("active", BG)],
            foreground=[("active", TEXT)],
            indicatorbackground=[("selected", ACCENT), ("active", FIELD)],
            indicatorforeground=[("selected", BG)],
        )

        style.configure(
            "TButton",
            background=FIELD,
            foreground=TEXT,
            font=base,
            bordercolor=BORDER,
            lightcolor=FIELD,
            darkcolor=FIELD,
            focuscolor=ACCENT,
            padding=(14, 6),
            relief="flat",
        )
        style.map(
            "TButton",
            background=[
                ("disabled", "#0a1220"),
                ("active", "#12233d"),
                ("pressed", "#0a1526"),
            ],
            foreground=[("disabled", "#42607f"), ("active", TEXT)],
            bordercolor=[("active", ACCENT)],
            lightcolor=[("active", "#12233d")],
            darkcolor=[("active", "#12233d")],
        )

        style.configure(
            "Primary.TButton",
            background=BLUE,
            foreground="#ffffff",
            bordercolor=BLUE,
            lightcolor=BLUE,
            darkcolor=BLUE,
            focuscolor=ACCENT,
            padding=(20, 7),
            relief="flat",
        )
        style.map(
            "Primary.TButton",
            background=[
                ("disabled", "#123a7a"),
                ("active", ACCENT),
                ("pressed", BLUE),
            ],
            foreground=[
                ("disabled", "#9fc0e8"),
                ("active", BG),
                ("pressed", "#ffffff"),
            ],
            bordercolor=[("active", ACCENT)],
            lightcolor=[("active", ACCENT)],
            darkcolor=[("active", ACCENT)],
        )

        style.configure(
            "Blue.Horizontal.TProgressbar",
            troughcolor="#0a1322",
            background=ACCENT,
            bordercolor="#0a1322",
            lightcolor=ACCENT,
            darkcolor=BLUE,
            thickness=14,
        )

    def _set_window_icon(self) -> None:
        png = core.resource_path(os.path.join("assets", "icon_128.png"))
        if not os.path.isfile(png):
            png = core.resource_path(os.path.join("assets", "icon_preview.png"))
        if os.path.isfile(png):
            try:
                photo = tk.PhotoImage(file=png)
                self._logo_photo = photo
                self.iconphoto(True, photo)
            except tk.TclError:
                self._logo_photo = None

        if os.name == "nt":
            ico = core.resource_path(os.path.join("assets", "icon.ico"))
            if os.path.isfile(ico):
                try:
                    self.iconbitmap(ico)
                except tk.TclError:
                    pass

    @staticmethod
    def _lerp(start: str, end: str, t: float) -> str:
        t = max(0.0, min(1.0, t))
        rgb = []
        for offset in (1, 3, 5):
            a = int(start[offset : offset + 2], 16)
            b = int(end[offset : offset + 2], 16)
            rgb.append(round(a + (b - a) * t))
        return "#{:02x}{:02x}{:02x}".format(*rgb)

    def _header_color(self, t: float) -> str:
        if t < 0.5:
            return self._lerp(ACCENT, BLUE, t / 0.5)
        return self._lerp(BLUE, BG, (t - 0.5) / 0.5)

    def _draw_header(self, event: tk.Event | None = None) -> None:
        canvas = self.header
        width = event.width if event is not None else canvas.winfo_width()
        height = event.height if event is not None else HEADER_HEIGHT
        if width <= 1:
            return

        canvas.delete("gradient")
        for y in range(height):
            color = self._header_color(y / max(1, height - 1))
            canvas.create_line(0, y, width, y, fill=color, tags="gradient")

        canvas.delete("content")
        center = width // 2
        if self._logo_photo is not None:
            canvas.create_image(center, 60, image=self._logo_photo, tags="content")
        canvas.create_text(
            center,
            146,
            text="Myytai",
            fill="#ffffff",
            font=(self._font_family, 24, "bold"),
            tags="content",
        )
        canvas.create_text(
            center,
            172,
            text="YouTube to MP3",
            fill="#d6ecff",
            font=(self._font_family, 10),
            tags="content",
        )
        canvas.tag_raise("content")

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self.header = tk.Canvas(
            self, height=HEADER_HEIGHT, bg=BG, highlightthickness=0, bd=0
        )
        self.header.grid(row=0, column=0, sticky="ew")
        self.header.bind("<Configure>", self._draw_header)

        body = ttk.Frame(self, style="TFrame")
        body.grid(row=1, column=0, sticky="nsew", padx=18, pady=(4, 14))
        body.columnconfigure(1, weight=1)

        pad = {"padx": 8, "pady": 6}

        ttk.Label(body, text="YouTube URL:").grid(row=0, column=0, sticky="e", **pad)
        self.url_entry = ttk.Entry(body, width=60)
        self.url_entry.grid(row=0, column=1, columnspan=2, sticky="ew", **pad)
        self.url_entry.bind("<Return>", self._on_url_changed)
        self.url_entry.bind("<FocusOut>", self._on_url_changed)

        ttk.Label(body, text="Output filename:").grid(
            row=1, column=0, sticky="e", **pad
        )
        self.name_entry = ttk.Entry(body, width=60)
        self.name_entry.grid(row=1, column=1, columnspan=2, sticky="ew", **pad)

        ttk.Label(body, text="Output folder:").grid(row=2, column=0, sticky="e", **pad)
        self.dir_entry = ttk.Entry(body, width=60)
        self.dir_entry.insert(0, os.getcwd())
        self.dir_entry.grid(row=2, column=1, sticky="ew", **pad)
        ttk.Button(body, text="Browse\u2026", command=self._browse).grid(
            row=2, column=2, sticky="w", **pad
        )

        self.progress = ttk.Progressbar(
            body,
            mode="determinate",
            maximum=100,
            style="Blue.Horizontal.TProgressbar",
        )
        self.progress.grid(row=5, column=0, columnspan=3, sticky="ew", **pad)

        self.cut_var = tk.BooleanVar(value=False)
        cut_frame = ttk.Frame(body)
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
        ttk.Label(cut_frame, text="(mm:ss or hh:mm:ss)", style="Muted.TLabel").pack(
            side="left", padx=(8, 0)
        )
        for entry in (self.start_entry, self.end_entry):
            entry.bind("<Return>", self._on_entry_edited)
            entry.bind("<FocusOut>", self._on_entry_edited)

        self.timeline = tk.Canvas(
            body,
            height=64,
            bg=FIELD,
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.timeline.grid(row=4, column=0, columnspan=3, sticky="ew", padx=8, pady=(0, 6))
        self.timeline.bind("<Configure>", self._draw_timeline)
        self.timeline.bind("<Button-1>", self._on_timeline_press)
        self.timeline.bind("<B1-Motion>", self._on_timeline_drag)
        self.timeline.bind("<ButtonRelease-1>", self._on_timeline_release)
        self.timeline.grid_remove()

        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(body, textvariable=self.status_var, style="Status.TLabel").grid(
            row=6, column=0, columnspan=3, sticky="w", **pad
        )

        buttons = ttk.Frame(body)
        buttons.grid(row=7, column=0, columnspan=3, pady=(0, 4))
        self.download_btn = ttk.Button(
            buttons, text="Download MP3", command=self._start, style="Primary.TButton"
        )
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
        on = self.cut_var.get()
        state = "normal" if on else "disabled"
        self.start_entry.configure(state=state)
        self.end_entry.configure(state=state)
        if on:
            self.timeline.grid()
            self._ensure_duration(force=True)
            self._draw_timeline()
        else:
            self.timeline.grid_remove()
            self._drag_handle = None

    def _on_url_changed(self, event: tk.Event | None = None) -> None:
        if self.cut_var.get():
            self._ensure_duration()

    def _ensure_duration(self, force: bool = False) -> None:
        url = self.url_entry.get().strip()
        if not url:
            return
        if url == self._duration_url:
            if self._duration is not None:
                self._sync_entries_from_timeline()
                self._draw_timeline()
                return
            if not force:
                return

        self._duration_gen += 1
        gen = self._duration_gen
        self._set_status("Loading timeline\u2026")
        threading.Thread(
            target=self._load_duration, args=(gen, url), daemon=True
        ).start()

    def _load_duration(self, gen: int, url: str) -> None:
        try:
            seconds = core.fetch_duration(url)
        except Exception as exc:  # noqa: BLE001 - report any failure to the UI
            self.events.put(("duration_error", (gen, url, str(exc))))
        else:
            self.events.put(("duration", (gen, url, seconds)))

    def _handle_duration(self, gen: int, url: str, seconds) -> None:
        if gen != self._duration_gen or url != self.url_entry.get().strip():
            return
        if not self.cut_var.get():
            return
        if not seconds or seconds <= 0:
            self._handle_duration_error(gen, url, "Could not determine song length.")
            return

        self._duration = float(seconds)
        self._duration_url = url
        self._timeline_start = 0.0
        self._timeline_end = self._duration
        self._sync_entries_from_timeline()
        self.timeline.grid()
        self._draw_timeline()
        self._set_status("Ready")

    def _handle_duration_error(self, gen: int, url: str, message: str) -> None:
        if gen != self._duration_gen or url != self.url_entry.get().strip():
            return
        self._duration = None
        self._duration_url = url
        self._set_status(f"Timeline unavailable: {message}")
        self._draw_timeline()

    @staticmethod
    def _set_entry_text(entry: ttk.Entry, text: str) -> None:
        state = entry.cget("state")
        entry.configure(state="normal")
        entry.delete(0, tk.END)
        entry.insert(0, text)
        entry.configure(state=state)

    def _sync_entries_from_timeline(self) -> None:
        if self._duration is None:
            return
        self._set_entry_text(self.start_entry, core.format_timestamp(self._timeline_start))
        self._set_entry_text(self.end_entry, core.format_timestamp(self._timeline_end))

    def _on_entry_edited(self, event: tk.Event | None = None) -> None:
        if not self.cut_var.get() or self._duration is None:
            return
        try:
            start = core.parse_timestamp(self.start_entry.get())
            end = core.parse_timestamp(self.end_entry.get())
        except ValueError:
            return
        start = 0.0 if start is None else start
        end = self._duration if end is None else end
        start = max(0.0, min(start, self._duration))
        end = max(0.0, min(end, self._duration))
        if end <= start:
            return
        self._timeline_start = start
        self._timeline_end = end
        self._draw_timeline()

    @staticmethod
    def _timeline_x(seconds: float, duration: float, width: int, pad: int = 22) -> float:
        frac = max(0.0, min(1.0, seconds / duration))
        return pad + frac * (width - 2 * pad)

    def _draw_timeline(self, event: tk.Event | None = None) -> None:
        canvas = self.timeline
        canvas.delete("all")
        width = canvas.winfo_width()
        height = canvas.winfo_height()
        if width <= 1:
            return

        pad = 22
        mid_y = max(1, height - 22)
        left = pad
        right = width - pad
        if right <= left:
            return

        canvas.create_line(
            left, mid_y, right, mid_y, fill=BORDER, width=4, capstyle="round"
        )

        duration = self._duration
        if not duration or duration <= 0:
            canvas.create_text(
                width // 2,
                mid_y - 16,
                text="Enter times manually",
                fill=MUTED,
                font=(self._font_family, 9),
            )
            return

        xs = self._timeline_x(self._timeline_start, duration, width, pad)
        xe = self._timeline_x(self._timeline_end, duration, width, pad)
        canvas.create_line(xs, mid_y, xe, mid_y, fill=ACCENT, width=4, capstyle="round")

        radius = 7
        for x, value in (
            (xs, self._timeline_start),
            (xe, self._timeline_end),
        ):
            canvas.create_oval(
                x - radius,
                mid_y - radius,
                x + radius,
                mid_y + radius,
                fill=ACCENT,
                outline=BG,
                width=2,
            )
            label_x = max(18, min(width - 18, x))
            canvas.create_text(
                label_x,
                mid_y - 20,
                text=core.format_timestamp(value),
                fill=TEXT,
                font=(self._font_family, 9),
            )

    def _timeline_time_at(self, x: int) -> float:
        if not self._duration:
            return 0.0
        width = self.timeline.winfo_width()
        pad = 22
        span = width - 2 * pad
        if span <= 0:
            return 0.0
        frac = max(0.0, min(1.0, (x - pad) / span))
        return frac * self._duration

    def _on_timeline_press(self, event: tk.Event) -> None:
        if not self._duration:
            return
        width = self.timeline.winfo_width()
        xs = self._timeline_x(self._timeline_start, self._duration, width)
        xe = self._timeline_x(self._timeline_end, self._duration, width)
        self._drag_handle = "start" if abs(event.x - xs) <= abs(event.x - xe) else "end"
        self._on_timeline_drag(event)

    def _on_timeline_drag(self, event: tk.Event) -> None:
        if not self._duration or self._drag_handle is None:
            return
        value = self._timeline_time_at(event.x)
        gap = max(0.1, min(1.0, self._duration * 0.01))
        if self._drag_handle == "start":
            self._timeline_start = max(
                0.0, min(value, self._timeline_end - gap)
            )
        else:
            self._timeline_end = min(
                self._duration, max(value, self._timeline_start + gap)
            )
        self._sync_entries_from_timeline()
        self._draw_timeline()

    def _on_timeline_release(self, event: tk.Event) -> None:
        self._drag_handle = None

    def _clear_inputs(self) -> None:
        self.url_entry.delete(0, tk.END)
        self.name_entry.delete(0, tk.END)
        self._duration_gen += 1
        self._duration = None
        self._duration_url = None
        self._timeline_start = 0.0
        self._timeline_end = 0.0
        self._drag_handle = None
        self.cut_var.set(False)
        self._set_entry_text(self.start_entry, "")
        self._set_entry_text(self.end_entry, "")
        self._toggle_cut()
        self.timeline.delete("all")
        self.url_entry.focus_set()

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
            full_range = (
                self._duration is not None
                and start_time is not None
                and end_time is not None
                and start_time <= 0.0
                and end_time >= self._duration - 0.5
            )
            if full_range:
                # The whole song is selected; download it normally to avoid an
                # unnecessary re-encode through the range path.
                start_time = None
                end_time = None
            if start_time is None and end_time is None and not full_range:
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
        if start_time is not None or end_time is not None:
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
            self._clear_inputs()
            messagebox.showinfo("Download complete", f"Saved MP3 to:\n{payload}")
        elif kind == "error":
            self._finish()
            self._set_status("Error")
            messagebox.showerror("Download failed", payload)
        elif kind == "cancelled":
            self._finish()
            self.progress.configure(value=0)
            self._set_status("Cancelled")
        elif kind == "duration":
            self._handle_duration(*payload)
        elif kind == "duration_error":
            self._handle_duration_error(*payload)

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
