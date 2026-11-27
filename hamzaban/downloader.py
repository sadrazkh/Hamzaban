"""Resumable model downloads with progress, used by both the app (DownloadManager) and the CLI script."""
from __future__ import annotations

import json
import logging
import queue
import shutil
import tarfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from . import config
from .catalog import BY_KEY, Item

log = logging.getLogger("download")
UA = {"User-Agent": "hamzaban-downloader/0.1"}
COMPLETE = ".complete"
Progress = Callable[[int, int, float], None]  # done_bytes, total_bytes, bytes_per_sec


class Cancelled(Exception):
    pass


def fetch(url: str, out: Path, expected: int | None = None, progress: Progress | None = None,
          cancelled: Callable[[], bool] = lambda: False, offset: int = 0, grand_total: int = 0) -> Path:  # fmt: skip
    """Download url -> out, resuming a .part file. `offset/grand_total` let several files share one progress bar."""
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists() and (expected is None or out.stat().st_size == expected):
        if progress:
            progress(offset + out.stat().st_size, grand_total or out.stat().st_size, 0)
        return out
    part = out.with_suffix(out.suffix + ".part")
    if out.exists() and expected and out.stat().st_size < expected and not part.exists():
        out.replace(part)  # a truncated earlier download: continue it instead of starting over
    elif out.exists():
        out.unlink()
    for attempt in range(8):
        have = part.stat().st_size if part.exists() else 0
        req = urllib.request.Request(url, headers=UA)
        if have:
            req.add_header("Range", f"bytes={have}-")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                if have and r.status != 206:
                    have = 0
                total = int(r.headers.get("Content-Length", 0)) + have
                done, t0, last, done0 = have, time.time(), 0.0, have
                with open(part, "ab" if have else "wb") as f:
                    while chunk := r.read(1 << 18):
                        if cancelled():
                            raise Cancelled
                        f.write(chunk)
                        done += len(chunk)
                        now = time.time()
                        if progress and now - last > 0.5:
                            progress(offset + done, grand_total or total, (done - done0) / max(now - t0, 1e-6))
                            last = now
            # A connection that closes early ends the read loop without an error: check the size.
            got = part.stat().st_size
            want = expected or total
            if want and got < want:
                raise IOError(f"incomplete ({got}/{want} bytes)")
            if expected and got > expected:
                part.unlink()
                raise IOError(f"too large ({got}/{expected} bytes), restarting")
            break
        except Cancelled:
            raise
        except Exception as e:  # network hiccup or early close -> resume
            log.warning("retry %s: %s", out.name, e)
            time.sleep(2 * (attempt + 1))
    else:
        raise RuntimeError(f"download of {out.name} failed")
    part.replace(out)
    return out


def hf_files(repo: str) -> list[dict]:
    url = f"https://huggingface.co/api/models/{repo}/tree/main"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return [f for f in json.load(r) if f["type"] == "file"]


def install(item: Item, progress: Progress | None = None, cancelled: Callable[[], bool] = lambda: False) -> None:
    s = item.spec
    dest = item.base / s["dest"]
    tmp_dir = config.MODELS / "_downloads"
    if "hf" in s:
        wanted = s.get("files")
        files = [f for f in hf_files(s["hf"]) if f["path"] != ".gitattributes" and (not wanted or f["path"] in wanted)]
        grand = sum(int(f.get("size") or 0) for f in files)
        off = 0
        for f in sorted(files, key=lambda f: int(f.get("size") or 0)):  # small files first
            url = f"https://huggingface.co/{s['hf']}/resolve/main/{f['path']}"
            fetch(url, dest / f["path"], f.get("size"), progress, cancelled, off, grand)
            off += int(f.get("size") or 0)
        # marker written only after every file arrived with the right size
        (dest / COMPLETE).write_text(json.dumps({f["path"]: f.get("size") for f in files}), "utf-8")
    elif "url" in s:
        fetch(s["url"], dest, None, progress, cancelled)
    elif "tar" in s:
        if item.installed():
            return
        fname = s["tar"].rsplit("/", 1)[1]
        archive = fetch(s["tar"], tmp_dir / fname, None, progress, cancelled)
        dest.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "r:bz2") as t:
            t.extractall(dest, filter="data")
        archive.unlink()
    elif "zip" in s:
        if item.installed():
            return
        fname = s["zip"].rsplit("/", 1)[1]
        archive = fetch(s["zip"], tmp_dir / fname, None, progress, cancelled)
        tmp = dest.with_name(dest.name + "_tmp")
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        server = next(tmp.rglob("llama-server.exe"))
        shutil.rmtree(dest, ignore_errors=True)
        shutil.move(str(server.parent), str(dest))
        shutil.rmtree(tmp, ignore_errors=True)
        archive.unlink()


def uninstall(item: Item) -> None:
    t = item.target
    if t.is_dir():
        shutil.rmtree(t, ignore_errors=True)
    elif t.exists():
        t.unlink()


class DownloadManager:
    """One download at a time (bandwidth is the bottleneck), progress pushed as events."""

    def __init__(self, publish: Callable[[dict], None], on_installed: Callable[[Item], None] | None = None):
        self.publish = publish
        self.on_installed = on_installed
        self.q: queue.Queue[str] = queue.Queue()
        self.state: dict[str, dict] = {}  # key -> {status, done, total, speed, error}
        self._cancel: set[str] = set()
        self._lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True, name="downloads").start()

    def snapshot(self) -> dict[str, dict]:
        with self._lock:
            return {k: dict(v) for k, v in self.state.items()}

    def enqueue(self, keys: list[str]) -> None:
        for k in keys:
            item = BY_KEY.get(k)
            if not item or item.installed():
                continue
            with self._lock:
                st = self.state.get(k, {}).get("status")
                if st in ("queued", "downloading"):
                    continue
                self._cancel.discard(k)
                self.state[k] = {"status": "queued", "done": 0, "total": item.size_mb * 1_000_000, "speed": 0, "error": ""}
            self._emit(k)
            self.q.put(k)

    def cancel(self, key: str) -> None:
        with self._lock:
            self._cancel.add(key)
            if self.state.get(key, {}).get("status") == "queued":
                self.state.pop(key, None)
        self.publish({"type": "dl", "key": key, "state": None})

    def busy(self) -> bool:
        return any(v["status"] in ("queued", "downloading") for v in self.snapshot().values())

    def _emit(self, key: str) -> None:
        with self._lock:
            st = dict(self.state[key]) if key in self.state else None
        self.publish({"type": "dl", "key": key, "state": st})

    def _run(self) -> None:
        while True:
            key = self.q.get()
            if key in self._cancel or key not in self.state:
                continue
            item = BY_KEY[key]
            with self._lock:
                self.state[key]["status"] = "downloading"
            self._emit(key)

            def prog(done: int, total: int, speed: float, key=key):
                with self._lock:
                    self.state[key].update(done=done, total=total or self.state[key]["total"], speed=speed)
                self._emit(key)

            try:
                install(item, prog, lambda: key in self._cancel)
                with self._lock:
                    self.state.pop(key, None)
                self.publish({"type": "dl", "key": key, "state": None, "installed": True})
                if self.on_installed:
                    self.on_installed(item)
            except Cancelled:
                with self._lock:
                    self.state.pop(key, None)
                self.publish({"type": "dl", "key": key, "state": None})
            except Exception as ex:
                log.exception("download %s failed", key)
                with self._lock:
                    self.state[key].update(status="error", error=str(ex)[:300])
                self._emit(key)
