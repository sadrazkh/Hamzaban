"""Download Hamzaban's models from the command line (the app's settings page does the same thing with a UI).

Usage:  python scripts/download_models.py                 # everything
        python scripts/download_models.py --required      # only what the app needs to run
        python scripts/download_models.py --only nava tts-fa-gyro
        python scripts/download_models.py --list

Re-running is safe: finished files are skipped, partial files are resumed.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except AttributeError:
    pass

from hamzaban.catalog import BY_KEY, CATALOG  # noqa: E402
from hamzaban.downloader import install  # noqa: E402


def _mb(n: float) -> str:
    return f"{n / 1e6:,.0f}MB"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--skip", nargs="*", default=[])
    ap.add_argument("--required", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for i in CATALOG:
            print(f"{'[x]' if i.installed() else '[ ]'} {i.key:16} {i.size_mb:>6} MB  {'required' if i.required else ''}")
        return 0
    items = [BY_KEY[k] for k in a.only] if a.only else [i for i in CATALOG if i.required or not a.required]
    failed = []
    for item in items:
        if item.key in a.skip:
            continue
        print(f"[{item.key}] {item.title}", flush=True)
        if item.installed():
            print("  ok (already installed)", flush=True)
            continue
        last = [0.0]

        def prog(done, total, speed):
            if time.time() - last[0] > 2:
                last[0] = time.time()
                pct = f"{100 * done / total:5.1f}%" if total else ""
                print(f"  ...  {pct} {_mb(done)} @ {speed / 1e6:.1f}MB/s", flush=True)

        try:
            install(item, prog)
            print("  done", flush=True)
        except Exception as e:
            print(f"  FAILED: {e}", flush=True)
            failed.append(item.key)
    print("ALL DONE" if not failed else f"FAILED: {failed}", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
