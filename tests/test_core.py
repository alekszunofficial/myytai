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
