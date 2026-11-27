"""Run live mode on an audio/video file at real-time speed and print what happens (no microphone or speakers).

    .venv\\Scripts\\python scripts\\live_test.py samples\\demo.mp4 --src en --tgt fa
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from hamzaban import gpu  # noqa: E402

gpu.setup_dll_paths()


class SilentPlayer:
    """Stands in for the speaker: records what would be played."""

    def __init__(self, device=None, on_start=None):
        import threading

        self.on_start, self.items, self.playing = on_start, [], threading.Event()

    def play(self, samples, sr, meta=None):
        self.items.append((len(samples) / sr, meta))
        if self.on_start:
            self.on_start(meta or {})

    def pending(self):
        return 0

    def queued_seconds(self):
        return 0.0

    def close(self):
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--src", default="en")
    ap.add_argument("--tgt", default="fa")
    a = ap.parse_args()

    from hamzaban import live
    from hamzaban.server import engines

    live.Player = SilentPlayer
    t0 = time.time()

    def publish(ev):
        if ev["type"] == "live_seg":
            st = ev["stage"]
            if st == "text":
                print(f"{time.time() - t0:6.1f}s  heard   ({ev['t']:.2f}s after sentence end): {ev['src']}")
            elif st == "translated":
                print(f"{time.time() - t0:6.1f}s  translated ({ev['t']:.2f}s): {ev['tgt']}")
            elif st == "speaking":
                print(f"{time.time() - t0:6.1f}s  dub starts  ({ev['t']:.2f}s after sentence end, speed x{ev['speed']})")
        elif ev["type"] in ("live_error", "live_state"):
            print(ev)

    engines.asr._get(engines.asr.model_name_for(a.src))  # warm up so the first sentence is representative
    s = live.LiveSession(engines, publish, {"source": "file", "input": str(Path(a.file).resolve()), "src_lang": a.src,
                                             "tgt_lang": a.tgt, "dub": True, "half_duplex": False})  # fmt: skip
    s.start()
    dur = len(s.capture.audio) / 16000
    time.sleep(dur + 6)
    s.stop()
    engines.mt.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
