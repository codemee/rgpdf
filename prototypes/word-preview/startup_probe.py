"""Measure where the fixed start-up cost of the built-in converter goes.

Usage: uv run python prototypes/word-preview/startup_probe.py SOURCE.docx [runs]
"""
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

source = Path(sys.argv[1]).resolve()
runs = int(sys.argv[2]) if len(sys.argv) > 2 else 1

for index in range(runs):
    t0 = time.perf_counter()
    proc = subprocess.Popen(
        [sys.executable, "-m", "rgpdf.ooxml_worker"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    stamps = {}

    def wait_for(kind):
        for line in proc.stdout:
            event = json.loads(line)
            if event["event"] == kind:
                return event
            if event["event"] == "error":
                raise SystemExit(event["message"])

    wait_for("ready")
    stamps["ready"] = time.perf_counter() - t0
    for name in ("job1", "job2"):
        out = Path(tempfile.mkdtemp()) / "o.pdf"
        t1 = time.perf_counter()
        proc.stdin.write((json.dumps({"source": str(source), "destination": str(out), "quality": "fast"}) + "\n").encode())
        proc.stdin.flush()
        begin = wait_for("begin")
        stamps[f"{name}_begin"] = time.perf_counter() - t1
        wait_for("done")
        stamps[f"{name}_total"] = time.perf_counter() - t1
    proc.stdin.close()
    proc.wait(30)
    print(f"run {index + 1}: " + "  ".join(f"{k}={v:.2f}s" for k, v in stamps.items()), flush=True)
