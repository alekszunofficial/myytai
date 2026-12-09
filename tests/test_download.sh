#!/usr/bin/env bash
# Network smoke test: downloads a known YouTube URL and asserts an MP3 exists.
# Override the URL with TEST_URL=... if the default becomes unavailable.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

URL="${TEST_URL:-https://www.youtube.com/watch?v=jNQXAC9IVRw}"
OUT_DIR="$(mktemp -d)"
trap 'rm -rf "$OUT_DIR"' EXIT

.venv/bin/python - "$URL" "$OUT_DIR" <<'PY'
import os
import sys

import core

url, out_dir = sys.argv[1], sys.argv[2]
path = core.download(url, "test-download", out_dir, progress_cb=lambda event: None)
if not path or not os.path.isfile(path):
    raise SystemExit(f"FAIL: no MP3 produced (got {path!r})")
if os.path.getsize(path) == 0:
    raise SystemExit(f"FAIL: empty MP3 at {path}")
print(f"OK: {path} ({os.path.getsize(path)} bytes)")
PY
