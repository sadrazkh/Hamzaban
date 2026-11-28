"""FastAPI backend: REST API, a WebSocket event stream, media streaming (with HTTP Range) and the web UI."""
from __future__ import annotations

import asyncio
import json
import logging
import time
import mimetypes
import os
import subprocess
import sys
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

import shutil

from . import __version__, config, gpu, media
from .catalog import BY_KEY, CATALOG, missing_required
from .downloader import DownloadManager, uninstall
from .engines.asr import ASR
from .engines import gemini as gem
from .engines.mt import Translator
from .engines.tts import TTS
from .movie import JobManager

log = logging.getLogger("server")


class Hub:
    """Thread-safe fan-out of JSON events to every connected WebSocket."""

    def __init__(self):
        self.loop: asyncio.AbstractEventLoop | None = None
        self.clients: set[asyncio.Queue] = set()

    def publish(self, ev: dict) -> None:
        if self.loop:
            self.loop.call_soon_threadsafe(self._fan, ev)

    def _fan(self, ev: dict) -> None:
        for q in list(self.clients):
            if q.qsize() < 1000:
                q.put_nowait(ev)


class Engines:
    def __init__(self, use_gpu: bool):
        self.asr = ASR(use_gpu)
        self.mt = Translator(use_gpu)
        self.tts = TTS()


settings = config.load_settings()
hub = Hub()
engines = Engines(settings.get("gpu", True))
engines.gemini = gem.Gemini(lambda: settings.get("gemini", {}))
jobs = JobManager(engines, hub.publish)
live_session = None
live_lock = threading.Lock()
downloads = DownloadManager(hub.publish, lambda item: _on_installed(item))

@asynccontextmanager
async def lifespan(_app):
    hub.loop = asyncio.get_running_loop()
    yield
    stop_all()


app = FastAPI(title="Hamzaban", version=__version__, lifespan=lifespan)


def stop_all():
    global live_session
    with live_lock:
        if live_session:
            live_session.stop()
            live_session = None
    engines.mt.stop()


# ---------------------------------------------------------------- status / settings
def _models_status() -> dict:
    asr = engines.asr.available()
    return {
        "asr_turbo": asr["turbo"],
        "asr_nava": asr["nava"],
        "mt": config.MT_MODEL.exists(),
        "llama": config.LLAMA_SERVER.exists(),
        "vad": config.VAD_MODEL.exists(),
        "uvr": config.UVR_MODEL.exists(),
        "voices": len(engines.tts.voices),
        "ffmpeg": bool(media.FFMPEG),
    }


@app.get("/api/status")
def status():
    engines.tts.refresh()
    return {
        "version": __version__,
        "gpu": gpu.gpu_name(),
        "cuda": gpu.cuda_device_count(),
        "asr_device": engines.asr.device,
        "mt_running": engines.mt.running(),
        "mt_device": engines.mt.device,
        "models": _models_status(),
        "voices": [{"id": v.id, "lang": v.lang, "label_fa": v.label, "label_en": v.label_en, "gender": v.gender}
                   for v in engines.tts.voices.values()] + _gemini_voices(),
        "gemini": {"configured": engines.gemini.configured(), "text_models": gem.TEXT_MODELS,
                   "tts_models": gem.TTS_MODELS, "key_url": gem.KEY_URL},
        "langs": [{"code": k, "fa": v[0], "en": v[1], "rtl": k in config.RTL_LANGS} for k, v in config.LANGS.items()],
        "live": live_session is not None,
        "downloading": downloads.busy(),
        "missing_required": [{"key": i.key, "title": i.title, "size_mb": i.size_mb} for i in missing_required()],
        "paths": {"root": str(config.ROOT), "models": str(config.MODELS), "data": str(config.DATA)},
    }


def _gemini_voices() -> list[dict]:
    if not engines.gemini.configured():
        return []
    return [{"id": f"gemini:{n}", "lang": "*", "online": True, "label_en": f"{n} · {en}", "label_fa": f"{n} · {fa}",
             "gender": g} for n, en, fa, g in gem.VOICES]  # fmt: skip


def _public_settings() -> dict:
    """Settings for the UI: the Gemini key is replaced by whether one is set and its last 4 characters."""
    s = json.loads(json.dumps(settings))
    g = s.setdefault("gemini", {})
    key = (g.pop("api_key", "") or "").strip()
    g["has_key"] = engines.gemini.configured()
    g["key_hint"] = f"…{key[-4:]}" if len(key) >= 8 else ("env" if g["has_key"] else "")
    return s


@app.get("/api/settings")
def get_settings():
    return _public_settings()


@app.post("/api/settings")
async def set_settings(req: Request):
    body = await req.json()
    g = body.get("gemini")
    if isinstance(g, dict):
        g.pop("has_key", None)
        g.pop("key_hint", None)
        if "api_key" in g:
            g["api_key"] = (g["api_key"] or "").strip()
    for k, v in body.items():
        if isinstance(v, dict) and isinstance(settings.get(k), dict):
            settings[k].update(v)
        else:
            settings[k] = v
    config.save_settings(settings)
    return _public_settings()


@app.post("/api/gemini/test")
def gemini_test():
    """One tiny translation and one tiny speech request, to check the key, the models and the voice."""
    g = engines.gemini
    try:
        t0 = time.time()
        tr = g.translate_batch(["Good evening. Welcome to the old library."], "en", "fa")[0] or ""
        t1 = time.time()
        audio, sr = g.tts(tr or "سلام", "Charon", g.style())
        t2 = time.time()
    except gem.GeminiError as ex:
        return {"ok": False, "error": ex.code, "info": ex.detail}
    return {"ok": True, "translation": tr, "text_ms": int((t1 - t0) * 1000), "tts_ms": int((t2 - t1) * 1000),
            "audio_s": round(len(audio) / sr, 2)}  # fmt: skip


@app.get("/api/gemini/sample")
def gemini_sample(voice: str, lang: str = "fa"):
    try:
        return Response(engines.gemini.sample(voice, lang), media_type="audio/wav")
    except gem.GeminiError as ex:
        raise HTTPException(400, ex.code)


# ---------------------------------------------------------------- model manager
@app.get("/api/models")
def models_list():
    st = downloads.snapshot()
    free = shutil.disk_usage(config.MODELS if config.MODELS.exists() else config.ROOT).free
    return {"items": [dict(i.to_dict(), dl=st.get(i.key)) for i in CATALOG], "free_bytes": free}


@app.post("/api/models/download")
async def models_download(req: Request):
    keys = (await req.json()).get("keys") or [i.key for i in CATALOG if not i.installed()]
    downloads.enqueue(keys)
    return {"ok": True}


@app.post("/api/models/{key}/cancel")
def models_cancel(key: str):
    downloads.cancel(key)
    return {"ok": True}


@app.delete("/api/models/{key}")
def models_delete(key: str):
    item = BY_KEY.get(key) or _404()
    if item.required:
        raise HTTPException(400, "model_required")
    if item.group == "asr":
        engines.asr.unload()
    elif item.group == "tts":
        engines.tts.forget()
    uninstall(item)
    engines.tts.refresh()
    hub.publish({"type": "models_changed"})
    return {"ok": True}


def _on_installed(item):
    engines.tts.refresh()
    hub.publish({"type": "models_changed"})


# ---------------------------------------------------------------- movie jobs
@app.get("/api/jobs")
def list_jobs():
    return jobs.list()


@app.post("/api/jobs")
async def create_job(req: Request):
    b = await req.json()
    path = (b.get("path") or "").strip().strip('"')
    opts = {k: b.get(k, settings["movie"].get(k)) for k in ("src_lang", "tgt_lang", "voice", "dub", "bg_mode", "pace", "mt")}
    settings["movie"].update(opts)
    config.save_settings(settings)
    try:
        j = jobs.create(path, opts)
    except FileNotFoundError:
        raise HTTPException(404, "file_not_found")
    return j.to_dict()


@app.get("/api/jobs/{jid}/lines")
def job_lines(jid: str):
    j = jobs.jobs.get(jid) or _404()
    return j.lines()


@app.post("/api/jobs/{jid}/cancel")
def job_cancel(jid: str):
    jobs.cancel(jid)
    return {"ok": True}


@app.post("/api/jobs/{jid}/retry")
def job_retry(jid: str):
    return jobs.retry(jid).to_dict()


@app.delete("/api/jobs/{jid}")
def job_delete(jid: str):
    jobs.delete(jid)
    return {"ok": True}


@app.post("/api/jobs/{jid}/export")
async def job_export(jid: str, req: Request):
    """Start an export: {"format": "mkv" | "mp4", "burn": bool}. Progress arrives as job events."""
    if jid not in jobs.jobs:
        _404()
    b = await req.json() if (await req.body()) else {}
    try:
        jobs.export(jid, b.get("format", "mkv"), bool(b.get("burn")))
    except RuntimeError as ex:
        raise HTTPException(409, str(ex))
    return jobs.jobs[jid].to_dict()


@app.post("/api/jobs/{jid}/redub")
async def job_redub(jid: str, req: Request):
    """Rebuild only the dub with another voice, pace or background mode: {"voice", "pace", "bg_mode"}."""
    if jid not in jobs.jobs:
        _404()
    b = await req.json()
    try:
        return jobs.redub(jid, b).to_dict()
    except RuntimeError as ex:
        raise HTTPException(409, str(ex))


@app.post("/api/reveal")
async def reveal(req: Request):
    p = Path((await req.json()).get("path", ""))
    if p.exists() and sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", str(p)])
    return {"ok": p.exists()}


def _404():
    raise HTTPException(404, "not found")


@app.get("/media/{jid}/{name}")
def media_file(jid: str, name: str, request: Request):
    j = jobs.jobs.get(jid) or _404()
    if name == "video":
        path = Path(j.src) if j.video == "source" else j.dir / "preview.mp4"
    elif name in ("orig.m4a", "dub.m4a", "src.srt", "tgt.srt"):
        path = j.dir / name
    else:
        _404()
    if not path.exists():
        _404()
    return _ranged(path, request)


def _ranged(path: Path, request: Request) -> Response:
    """File response with HTTP Range support (needed for seeking in <video>/<audio>)."""
    size = path.stat().st_size
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if path.suffix == ".m4a":
        ctype = "audio/mp4"
    rng = request.headers.get("range")
    if not rng:
        return FileResponse(path, media_type=ctype, headers={"Accept-Ranges": "bytes"})
    try:
        units, spec = rng.split("=", 1)
        a, b = spec.split(",")[0].split("-")
        start = int(a) if a else max(size - int(b), 0)
        end = int(b) if (a and b) else size - 1
    except ValueError:
        return Response(status_code=416)
    end = min(end, size - 1)
    if start > end:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
    length = end - start + 1

    def it():
        with open(path, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                left -= len(chunk)
                yield chunk

    return StreamingResponse(it(), status_code=206, media_type=ctype, headers={
        "Content-Range": f"bytes {start}-{end}/{size}", "Accept-Ranges": "bytes", "Content-Length": str(length)})  # fmt: skip


# ---------------------------------------------------------------- live
@app.get("/api/devices")
def devices():
    from .audio_io import list_devices

    return list_devices()


@app.post("/api/live/start")
async def live_start(req: Request):
    b = await req.json()
    settings["live"].update({k: v for k, v in b.items() if k in settings["live"]})
    config.save_settings(settings)

    def run():
        global live_session
        from .live import LiveSession

        with live_lock:
            if live_session:
                live_session.stop()
                live_session = None
            try:
                hub.publish({"type": "live_state", "running": False, "starting": True})
                s = LiveSession(engines, hub.publish, dict(settings["live"]))
                s.start()
                live_session = s
            except Exception as ex:
                log.exception("live start failed")
                hub.publish({"type": "live_error", "error": str(ex)})
                hub.publish({"type": "live_state", "running": False})

    threading.Thread(target=run, daemon=True).start()
    return {"ok": True}


@app.post("/api/live/stop")
def live_stop():
    global live_session
    with live_lock:
        if live_session:
            live_session.stop()
            live_session = None
    return {"ok": True}


# ---------------------------------------------------------------- events
@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    q: asyncio.Queue = asyncio.Queue()
    hub.clients.add(q)
    try:
        while True:
            ev = await q.get()
            await sock.send_json(ev)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        hub.clients.discard(q)


# ---------------------------------------------------------------- UI
@app.get("/")
def index():
    return FileResponse(config.WEB / "index.html", headers={"Cache-Control": "no-store"})


app.mount("/", StaticFiles(directory=str(config.WEB)), name="web")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")
