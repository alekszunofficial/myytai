#!/usr/bin/env python3
"""Offline unit tests for core.py (no network access)."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import core


class SanitizeNameTests(unittest.TestCase):
    def test_strips_mp3_and_whitespace(self):
        self.assertEqual(core.sanitize_name("  song.mp3 "), "song")
        self.assertEqual(core.sanitize_name("song.MP3"), "song")

    def test_strips_directories(self):
        self.assertEqual(core.sanitize_name("../../etc/passwd"), "passwd")

    def test_replaces_invalid_characters(self):
        self.assertEqual(core.sanitize_name('a<b>c:d"e'), "a_b_c_d_e")
        self.assertEqual(core.sanitize_name("a<b>c:d\"e/f"), "f")

    def test_empty_becomes_default(self):
        self.assertEqual(core.sanitize_name("   "), "download")
        self.assertEqual(core.sanitize_name(".mp3"), "download")


class BuildOptionsTests(unittest.TestCase):
    def test_outtmpl_and_postprocessor(self):
        opts = core.build_options("My Song", "/tmp/out", "/opt/ffmpeg/ffmpeg")
        self.assertTrue(opts["outtmpl"].endswith("My Song.%(ext)s"))
        self.assertEqual(opts["ffmpeg_location"], "/opt/ffmpeg")
        self.assertEqual(opts["postprocessors"][0]["key"], "FFmpegExtractAudio")
        self.assertEqual(opts["postprocessors"][0]["preferredcodec"], "mp3")

    def test_progress_hook_registered(self):
        hook = lambda event: None
        opts = core.build_options("x", "/tmp", "/tmp/ffmpeg", progress_hook=hook)
        self.assertEqual(opts["progress_hooks"], [hook])

    def test_no_cut_has_no_download_ranges(self):
        opts = core.build_options("x", "/tmp", "/tmp/ffmpeg")
        self.assertNotIn("download_ranges", opts)
        self.assertNotIn("force_keyframes_at_cuts", opts)

    def test_cut_builds_download_range(self):
        opts = core.build_options(
            "x", "/tmp", "/tmp/ffmpeg", start_time=30, end_time=45
        )
        ranges = list(opts["download_ranges"]({"duration": 200}, None))
        self.assertEqual(ranges, [{"start_time": 30.0, "end_time": 45.0}])
        self.assertTrue(opts["force_keyframes_at_cuts"])

    def test_cut_without_end_runs_to_song_end(self):
        opts = core.build_options("x", "/tmp", "/tmp/ffmpeg", start_time=30)
        ranges = list(opts["download_ranges"]({"duration": 200}, None))
        self.assertEqual(ranges, [{"start_time": 30.0, "end_time": float("inf")}])

    def test_cut_without_start_begins_at_zero(self):
        opts = core.build_options("x", "/tmp", "/tmp/ffmpeg", end_time=45)
        ranges = list(opts["download_ranges"]({"duration": 200}, None))
        self.assertEqual(ranges, [{"start_time": 0.0, "end_time": 45.0}])

    def test_invalid_cut_order_rejected(self):
        with self.assertRaises(ValueError):
            core.build_options(
                "x", "/tmp", "/tmp/ffmpeg", start_time=45, end_time=30
            )


class FormatTimestampTests(unittest.TestCase):
    def test_formats_hms(self):
        self.assertEqual(core.format_timestamp(0), "00:00:00")
        self.assertEqual(core.format_timestamp(90), "00:01:30")
        self.assertEqual(core.format_timestamp(3661), "01:01:01")

    def test_truncates_and_clamps(self):
        self.assertEqual(core.format_timestamp(59.9), "00:00:59")
        self.assertEqual(core.format_timestamp(-5), "00:00:00")
        self.assertEqual(core.format_timestamp(None), "00:00:00")
        self.assertEqual(core.format_timestamp(float("inf")), "00:00:00")


class FetchDurationTests(unittest.TestCase):
    def _fake_ydl(self, info):
        fake = mock.MagicMock()
        fake.__enter__.return_value.extract_info.return_value = info
        return fake

    def test_returns_duration_in_seconds(self):
        fake = self._fake_ydl({"duration": 213.5})
        with mock.patch("core.yt_dlp.YoutubeDL", return_value=fake):
            self.assertEqual(core.fetch_duration("https://example.com/v"), 213.5)

    def test_uses_first_playlist_entry(self):
        fake = self._fake_ydl({"entries": [{"duration": 90}]})
        with mock.patch("core.yt_dlp.YoutubeDL", return_value=fake):
            self.assertEqual(core.fetch_duration("https://example.com/v"), 90.0)

    def test_missing_duration_is_none(self):
        fake = self._fake_ydl({})
        with mock.patch("core.yt_dlp.YoutubeDL", return_value=fake):
            self.assertIsNone(core.fetch_duration("https://example.com/v"))


class ParseTimestampTests(unittest.TestCase):
    def test_blank_is_none(self):
        self.assertIsNone(core.parse_timestamp(""))
        self.assertIsNone(core.parse_timestamp("   "))

    def test_plain_seconds(self):
        self.assertEqual(core.parse_timestamp("90"), 90.0)
        self.assertEqual(core.parse_timestamp("90.5"), 90.5)

    def test_minutes_and_hours(self):
        self.assertEqual(core.parse_timestamp("1:30"), 90.0)
        self.assertEqual(core.parse_timestamp("0:01:30"), 90.0)
        self.assertEqual(core.parse_timestamp(" 1:30.5 "), 90.5)

    def test_invalid_values(self):
        for text in ("abc", "1:xx", "1:2:3:4", "1:75", "-1", "1::30"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    core.parse_timestamp(text)


class ProgressTests(unittest.TestCase):
    def test_percent(self):
        self.assertEqual(core.progress_percent({"downloaded_bytes": 50, "total_bytes": 100}), 50)
        self.assertEqual(
            core.progress_percent({"downloaded_bytes": 10, "total_bytes_estimate": 40}), 25
        )
        self.assertIsNone(core.progress_percent({"total_bytes": 100}))
        self.assertIsNone(core.progress_percent({"downloaded_bytes": 1}))

    def test_percent_clamped(self):
        self.assertEqual(core.progress_percent({"downloaded_bytes": 300, "total_bytes": 100}), 100)


class LocateFFmpegTests(unittest.TestCase):
    def test_prefers_bundled_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = os.path.join(tmp, "ffmpeg")
            with open(fake, "w") as fh:
                fh.write("#!/bin/sh\n")
            os.chmod(fake, 0o755)
            with mock.patch.object(core, "resource_path", return_value=fake):
                self.assertEqual(core.locate_ffmpeg(), fake)

    def test_falls_back_to_path(self):
        with mock.patch.object(core, "resource_path", return_value="/nonexistent/ffmpeg"), \
             mock.patch("shutil.which", return_value="/usr/bin/ffmpeg"):
            self.assertEqual(core.locate_ffmpeg(), "/usr/bin/ffmpeg")

    def test_raises_when_missing(self):
        with mock.patch.object(core, "resource_path", return_value="/nonexistent/ffmpeg"), \
             mock.patch("shutil.which", return_value=None):
            with self.assertRaises(core.FFmpegNotFoundError):
                core.locate_ffmpeg()


if __name__ == "__main__":
    unittest.main()
