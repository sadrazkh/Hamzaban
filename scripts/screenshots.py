"""Capture README/site screenshots of a running Hamzaban server with headless Edge (Chrome DevTools Protocol).

    .venv\\Scripts\\python scripts\\screenshots.py --url http://127.0.0.1:8777 --player-job <id> --live-file samples\\demo.mp4
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parent.parent
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class Tab:
    def __init__(self, ws_url: str):
        self.ws = connect(ws_url, max_size=64 * 1024 * 1024)  # noqa: kept open for the whole run
        self.n = 0

    def call(self, method: str, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    def js(self, expr: str):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        return r.get("result", {}).get("value")

    def shot(self, out: Path) -> None:
        data = self.call("Page.captureScreenshot", format="png")["data"]
        out.write_bytes(base64.b64decode(data))
        print("saved", out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8777")
    ap.add_argument("--player-job")
    ap.add_argument("--player-t", default="10")
    ap.add_argument("--export-job", help="job id to show in the export dialog")
    ap.add_argument("--gemini", action="store_true", help="also shoot the Gemini settings card")
    ap.add_argument("--live-file")
    ap.add_argument("--live-src", default="en")
    ap.add_argument("--live-tgt", default="fa")
    ap.add_argument("--lang", default="fa", choices=["fa", "en"])
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    out = Path(a.out or ROOT / "docs" / "screenshots" / a.lang)
    out.mkdir(parents=True, exist_ok=True)

    port = 9333
    profile = tempfile.mkdtemp(prefix="hz-shot-")
    edge = subprocess.Popen([EDGE, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={profile}",
                             "--hide-scrollbars", "--mute-audio", "--window-size=1440,900", "about:blank"])  # fmt: skip
    try:
        for _ in range(60):
            try:
                pages = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list"))
                page = next(p for p in pages if p["type"] == "page")
                break
            except Exception:
                time.sleep(0.25)
        t = Tab(page["webSocketDebuggerUrl"])
        t.call("Page.enable")
        t.call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1.5, mobile=False)
        t.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])

        def open_(hash_: str, wait: float = 2.0):
            t.call("Page.navigate", url=f"{a.url}/?lang={a.lang}#{hash_}")
            time.sleep(wait)

        open_("movie")
        t.js("document.querySelector('.main').scrollTop = 0")
        time.sleep(0.6)
        t.shot(out / "movie.png")

        open_("settings")
        time.sleep(0.6)
        t.shot(out / "models.png")

        if a.player_job:
            open_(f"play/{a.player_job}/{a.player_t}/both", 3.5)
            t.js("document.getElementById('plStage').classList.remove('idle')")
            time.sleep(0.4)
            t.shot(out / "player.png")
            t.js("closePlayer()")

        if a.gemini:  # the Gemini card in settings
            open_("settings", 2.5)
            t.js("document.getElementById('gemCard').scrollIntoView({block: 'start'}); document.querySelector('.main').scrollTop -= 24")
            time.sleep(0.6)
            t.shot(out / "gemini.png")

        if a.export_job:  # the export dialog, MP4-for-TV selected
            open_("movie", 2.5)
            t.js(f"D.fmt = 'mp4'; D.burn = true; openExport({json.dumps(a.export_job)})")
            time.sleep(0.7)
            t.shot(out / "export.png")
            t.js("closeModal()")

        if a.live_file:
            open_("live", 2.5)
            saved = t.js("fetch('/api/settings').then(r => r.json())")
            body = {"source": "file", "input": str(Path(a.live_file).resolve()), "src_lang": a.live_src,
                    "tgt_lang": a.live_tgt, "dub": False, "half_duplex": False}  # fmt: skip
            t.js(f"fetch('/api/live/start', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body: JSON.stringify({json.dumps(body)})}}).then(r => r.ok)")
            time.sleep(54)
            t.js("document.querySelector('.main').scrollTop = 0")
            time.sleep(0.5)
            t.shot(out / "live.png")
            t.js("document.querySelector('.main').scrollTop = 10000")
            time.sleep(0.8)
            t.shot(out / "live-feed.png")
            t.js("fetch('/api/live/stop', {method:'POST'}).then(r => r.ok)")
            live = saved["live"]
            t.js(f"fetch('/api/settings', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body: JSON.stringify({{live: {json.dumps(live)}}})}}).then(r => r.ok)")
    finally:
        edge.terminate()


if __name__ == "__main__":
    main()
