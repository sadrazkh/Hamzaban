"""End-to-end check without the UI.

    .venv\\Scripts\\python scripts\\smoke_test.py samples\\test_stereo.mp4 [--tgt fa] [--bg auto|duck|center|separate]
    .venv\\Scripts\\python scripts\\smoke_test.py --mt-only "Hello, how are you?"
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except AttributeError:
    pass

from hamzaban import gpu  # noqa: E402

gpu.setup_dll_paths()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--src", default="auto")
    ap.add_argument("--tgt", default="fa")
    ap.add_argument("--bg", default="auto")
    ap.add_argument("--voice", default="")
    ap.add_argument("--mt-only")
    a = ap.parse_args()

    from hamzaban.server import engines, jobs

    if a.mt_only:
        t0 = time.time()
        print(engines.mt.translate(a.mt_only, "en", a.tgt), f"({time.time() - t0:.2f}s, {engines.mt.device})")
        engines.mt.stop()
        return 0

    done = threading.Event()
    j = jobs.create(str(Path(a.video).resolve()), {"src_lang": a.src, "tgt_lang": a.tgt, "voice": a.voice, "dub": True, "bg_mode": a.bg})
    t0 = time.time()
    last = ""
    while j.status in ("queued", "running"):
        s = f"{j.status} {j.stage} {j.to_dict()['progress'] * 100:.0f}%"
        if s != last:
            print(s, flush=True)
            last = s
        time.sleep(0.5)
    print("status:", j.status, j.error, f"in {time.time() - t0:.1f}s")
    print("timings:", j.timings, "| bg:", j.bg_mode_used, "| asr:", engines.asr.device, "| mt:", engines.mt.device)
    for r in j.lines()[:12]:
        print(f"[{r['start']:6.2f}-{r['end']:6.2f}] {r['src']}\n                  -> {r['tgt']}")
    print("files:", sorted(p.name for p in j.dir.iterdir()))
    print(json.dumps({"job": j.id}))
    engines.mt.stop()
    done.set()
    return 0 if j.status == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
