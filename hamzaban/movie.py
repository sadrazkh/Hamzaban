"""Movie mode: video file -> subtitles (original + translated) -> dubbed audio track.

Jobs run one at a time on a worker thread (they share the GPU). Every job lives in data/jobs/<id>/:
  job.json  lines.json  asr.wav  orig.m4a  [preview.mp4]  src.srt  tgt.srt  [bg.wav]  dub.wav  dub.m4a
"""
from __future__ import annotations

import json
import logging
import queue
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import soundfile as sf

from . import config, media
from .engines.asr import Line

log = logging.getLogger("movie")

STAGES = [  # key, label (the UI translates keys), share of total progress
    ("prepare", "prepare", 0.06),
    ("transcribe", "speech to text", 0.34),
    ("translate", "translate", 0.30),
    ("dub", "dub", 0.18),
    ("mix", "mix", 0.12),
]
USE_CONTEXT = config.TRANSLATE_WITH_CONTEXT  # previous two lines as context (see config)
# dub pace -> (preferred speaking speed, normal speed-up limit). "gentle" speaks a little slower and avoids
# rushing long lines, for older viewers; it lets lines run later instead and catches up in the pauses.
PACES = {"normal": (1.0, 1.5), "gentle": (0.92, 1.2)}


class Job:
    def __init__(self, src: str, opts: dict, jid: str | None = None):
        self.id = jid or uuid.uuid4().hex[:10]
        self.dir = config.JOBS / self.id
        self.src = src
        self.title = Path(src).stem
        self.opts = opts
        self.created = time.time()
        self.status = "queued"  # queued | running | done | error | cancelled
        self.stage = ""
        self.stages = {k: 0.0 for k, _, _ in STAGES}
        self.error = ""
        self.duration = 0.0
        self.audio_stream = 0
        self.channels = 2
        self.video = ""  # "source" | "preview.mp4"
        self.video_ready = False
        self.subs_ready = False
        self.dub_ready = False
        self.src_lang = opts.get("src_lang", "auto")
        self.tgt_lang = opts.get("tgt_lang", "fa")
        self.n_lines = 0
        self.timings: dict[str, float] = {}
        self.bg_mode_used = ""
        self.export_path = ""
        self.export: dict = {}  # running/finished export: status, fmt, progress, path, error
        self.resume = ""  # "dub": rebuild only the dub; "translate": translate again, then dub
        self.warning = ""  # e.g. "gemini_fallback": Gemini failed and the offline translator took over
        self.cancel_flag = threading.Event()

    # ---------- persistence ----------
    def to_dict(self) -> dict:
        prog = sum(self.stages[k] * w for k, _, w in STAGES)
        return {
            "id": self.id, "title": self.title, "src": self.src, "opts": self.opts, "created": self.created,
            "status": self.status, "stage": self.stage, "stages": self.stages, "progress": round(prog, 4),
            "error": self.error, "duration": self.duration, "video_ready": self.video_ready,
            "subs_ready": self.subs_ready, "dub_ready": self.dub_ready, "src_lang": self.src_lang,
            "tgt_lang": self.tgt_lang, "n_lines": self.n_lines, "timings": self.timings,
            "bg_mode_used": self.bg_mode_used, "video": self.video, "audio_stream": self.audio_stream,
            "channels": self.channels, "export_path": self.export_path, "export": self.export,
            "warning": self.warning,
        }  # fmt: skip

    def save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "job.json").write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=1), "utf-8")

    @classmethod
    def load(cls, d: Path) -> "Job":
        data = json.loads((d / "job.json").read_text("utf-8"))
        j = cls(data["src"], data.get("opts", {}), data["id"])
        for k in ("created", "status", "stage", "stages", "error", "duration", "video_ready", "subs_ready",
                  "dub_ready", "src_lang", "tgt_lang", "n_lines", "timings", "bg_mode_used", "video",
                  "audio_stream", "channels", "export_path", "warning"):  # fmt: skip
            if k in data:
                setattr(j, k, data[k])
        if j.status in ("running", "queued"):
            j.status, j.error = "error", "interrupted"
        return j

    def lines(self) -> list[dict]:
        p = self.dir / "lines.json"
        return json.loads(p.read_text("utf-8")) if p.exists() else []


class JobManager:
    def __init__(self, engines, publish):
        self.e = engines
        self.publish = publish
        self.jobs: dict[str, Job] = {}
        self.q: queue.Queue[Job] = queue.Queue()
        self._last_pub = 0.0
        for d in sorted(config.JOBS.iterdir()) if config.JOBS.exists() else []:
            if (d / "job.json").exists():
                try:
                    j = Job.load(d)
                    self.jobs[j.id] = j
                except Exception as ex:
                    log.warning("skip broken job %s: %s", d, ex)
        threading.Thread(target=self._worker, daemon=True, name="movie-worker").start()

    # ---------- api ----------
    def list(self) -> list[dict]:
        return [j.to_dict() for j in sorted(self.jobs.values(), key=lambda j: -j.created)]

    def create(self, src: str, opts: dict) -> Job:
        if not Path(src).is_file():
            raise FileNotFoundError(src)
        j = Job(src, opts)
        j.save()
        self.jobs[j.id] = j
        self.q.put(j)
        self._pub(j, force=True)
        return j

    def retry(self, jid: str) -> Job:
        old = self.jobs[jid]
        self.delete(jid)
        return self.create(old.src, old.opts)

    def redub(self, jid: str, opts: dict) -> Job:
        """Rebuild only the dub (new voice, pace or background mode), keeping the transcript and translation."""
        j = self.jobs[jid]
        if j.status in ("queued", "running") or j.export.get("status") == "running":
            raise RuntimeError("busy")
        if not j.subs_ready or not (j.dir / "lines.json").exists():
            raise RuntimeError("no_translation")
        retranslate = bool(opts.get("mt")) and opts["mt"] != j.opts.get("mt", "local")
        j.opts = {**j.opts, **{k: opts[k] for k in ("voice", "pace", "bg_mode", "mt") if opts.get(k)}, "dub": True}
        j.resume, j.status, j.error, j.dub_ready = ("translate" if retranslate else "dub"), "queued", "", False
        j.stages["dub"] = j.stages["mix"] = 0.0
        if retranslate:
            j.stages["translate"], j.warning = 0.0, ""
        j.cancel_flag = threading.Event()
        j.save()
        self.q.put(j)
        self._pub(j, force=True)
        return j

    def cancel(self, jid: str) -> None:
        j = self.jobs.get(jid)
        if j and j.status in ("queued", "running"):
            j.cancel_flag.set()
            if j.status == "queued":
                j.status = "cancelled"
                j.save()
                self._pub(j, force=True)

    def delete(self, jid: str) -> None:
        j = self.jobs.pop(jid, None)
        if j:
            j.cancel_flag.set()
            shutil.rmtree(j.dir, ignore_errors=True)
            self.publish({"type": "job_deleted", "id": jid})

    def _pub(self, j: Job, force: bool = False) -> None:
        now = time.time()
        if force or now - self._last_pub > 0.4:
            self._last_pub = now
            self.publish({"type": "job", "job": j.to_dict()})

    # ---------- worker ----------
    def _worker(self) -> None:
        while True:
            j = self.q.get()
            if j.cancel_flag.is_set() or j.id not in self.jobs:
                continue
            j.status = "running"
            self._pub(j, force=True)
            try:
                self._process(j)
                j.status, j.stage = "done", ""
            except InterruptedError:
                j.status, j.stage = "cancelled", ""
            except Exception as ex:
                log.exception("job %s failed", j.id)
                j.status, j.error = "error", str(ex)[:800]
            if j.id in self.jobs:
                j.save()
                self._pub(j, force=True)

    def _stage(self, j: Job, key: str):
        j.stage = key
        j.stages[key] = 0.0
        j.save()
        self._pub(j, force=True)
        t0 = time.time()

        def prog(p: float):
            j.stages[key] = max(0.0, min(1.0, p))
            self._pub(j)

        def done():
            j.stages[key] = 1.0
            j.timings[key] = round(time.time() - t0, 1)
            j.save()
            self._pub(j, force=True)

        return prog, done

    def _process(self, j: Job) -> None:
        cancelled = j.cancel_flag.is_set
        d = j.dir
        o = j.opts
        if j.resume in ("dub", "translate"):
            resume, j.resume = j.resume, ""
            info = media.probe(j.src)
            a = next((x for x in info.audio if x.index == j.audio_stream), None) or info.audio[0]
            rows = j.lines()
            if resume == "translate":
                self._translate(j, rows)
            self._dub_and_mix(j, info, a, rows, None)
            return

        # 1) prepare --------------------------------------------------------------------------
        prog, done = self._stage(j, "prepare")
        info = media.probe(j.src)
        if not info.audio:
            raise RuntimeError("no_audio")
        j.duration = info.duration
        a = media.pick_audio(info, o.get("src_lang"))
        j.audio_stream, j.channels = a.index, a.channels
        media.extract_audio(j.src, a.index, d / "asr.wav", d / "orig.m4a", info.duration, prog, cancelled)
        preview_thread = None
        if info.vcodec is None:
            j.video, j.video_ready = "", True
        elif media.playable_directly(j.src, info):
            j.video, j.video_ready = "source", True
        else:
            j.video = "preview.mp4"

            def _preview():
                try:
                    media.make_preview(j.src, d / "preview.mp4", info, cancelled=cancelled)
                    j.video_ready = True
                    self._pub(j, force=True)
                except Exception as ex:  # playback is still possible with audio + subtitles
                    log.warning("preview failed: %s", ex)

            preview_thread = threading.Thread(target=_preview, daemon=True)
            preview_thread.start()
        done()

        # 2) transcribe -----------------------------------------------------------------------
        if j.tgt_lang != o.get("src_lang") and o.get("mt") != "gemini":  # warm the local translator up meanwhile
            threading.Thread(target=self.e.mt.warm, daemon=True, name="mt-warm").start()
        prog, done = self._stage(j, "transcribe")
        src_lang = None if o.get("src_lang", "auto") == "auto" else o["src_lang"]
        lines, detected = self.e.asr.transcribe_file(str(d / "asr.wav"), src_lang, info.duration, prog, cancelled)
        j.src_lang = src_lang or detected
        rows = [{"i": i, "start": round(ln.start, 3), "end": round(ln.end, 3), "src": ln.text, "tgt": ""}
                for i, ln in enumerate(lines)]  # fmt: skip
        j.n_lines = len(rows)
        _write_json(d / "lines.json", rows)
        write_srt(d / "src.srt", [(r["start"], r["end"], r["src"]) for r in rows])
        done()

        self._translate(j, rows)
        self._dub_and_mix(j, info, a, rows, preview_thread)

    def _translate(self, j: Job, rows: list[dict]) -> None:
        cancelled = j.cancel_flag.is_set
        d, tgt = j.dir, j.tgt_lang
        prog, done = self._stage(j, "translate")
        j.warning = ""
        if j.src_lang == tgt:
            for r in rows:
                r["tgt"] = r["src"]
        else:
            todo = list(range(len(rows)))
            if j.opts.get("mt") == "gemini":
                from .engines.gemini import GeminiError

                try:
                    got = self.e.gemini.translate_all([r["src"] for r in rows], j.src_lang, tgt,
                                                      lambda p: prog(p * 0.9), cancelled)  # fmt: skip
                    for r, t in zip(rows, got):
                        r["tgt"] = t or ""
                    todo = [i for i, t in enumerate(got) if not t]
                    if self.e.gemini.last_error is not None:
                        j.warning = f"gemini_fallback:{self.e.gemini.last_error.code}"
                    if todo:
                        log.info("gemini left %d of %d lines; translating those offline", len(todo), len(rows))
                except GeminiError as ex:  # no key, bad key, limit, outage: the offline translator takes over
                    log.warning("gemini translation failed (%s %s); using the offline translator", ex.code, ex.detail)
                    j.warning = f"gemini_fallback:{ex.code}"
            if todo:
                self._translate_local(j, rows, todo, prog, cancelled)
        _write_json(d / "lines.json", rows)
        write_srt(d / "tgt.srt", [(r["start"], r["end"], r["tgt"]) for r in rows])
        j.subs_ready = True
        done()

    def _translate_local(self, j: Job, rows: list[dict], todo: list[int], prog, cancelled) -> None:
        d, tgt = j.dir, j.tgt_lang
        self.e.mt.start()
        n, finished = len(todo), 0

        def work(i: int) -> tuple[int, str]:
            if cancelled():
                raise InterruptedError
            ctx = [rows[k]["src"] for k in range(max(0, i - 2), i)] if USE_CONTEXT else None
            return i, self.e.mt.translate(rows[i]["src"], j.src_lang, tgt, ctx)

        with ThreadPoolExecutor(self.e.mt.parallel) as ex:
            futs = [ex.submit(work, i) for i in todo]
            for f in as_completed(futs):
                i, txt = f.result()
                rows[i]["tgt"] = txt
                finished += 1
                if finished % 20 == 0 or finished == n:
                    prog(finished / max(n, 1))
                    _write_json(d / "lines.json", rows)
        # second pass: lines whose translation copies a neighbour's are redone without context
        if USE_CONTEXT:
            from .engines.mt import looks_like_echo

            for i in todo:
                if i == 0:
                    continue
                lo = max(0, i - 2)
                prev_t = [rows[k]["tgt"] for k in range(lo, i)]
                prev_s = [rows[k]["src"] for k in range(lo, i)]
                if looks_like_echo(rows[i]["tgt"], rows[i]["src"], prev_t, prev_s):
                    log.info("redo line %d without context: %r", i, rows[i]["tgt"])
                    rows[i]["tgt"] = self.e.mt.translate(rows[i]["src"], j.src_lang, tgt, None)

    def _dub_and_mix(self, j: Job, info, a, rows: list[dict], preview_thread) -> None:
        cancelled = j.cancel_flag.is_set
        d, o, tgt = j.dir, j.opts, j.tgt_lang

        # 4) dub ------------------------------------------------------------------------------
        voice = o.get("voice") or self.e.tts.default_voice(tgt)
        online = bool(voice) and voice.startswith("gemini:")
        if not o.get("dub", True) or not voice or (not online and voice not in self.e.tts.voices):
            j.stages["dub"] = j.stages["mix"] = 1.0
            if preview_thread:
                preview_thread.join()
            return
        prog, done = self._stage(j, "dub")
        pace = o.get("pace", "normal")
        if online:  # speak every line once with Gemini (cached), then fit each to its slot by time-stretching
            name = voice.split(":", 1)[1]
            spoken = self.e.gemini.lines_audio([r["tgt"] for r in rows], name, self.e.gemini.style(pace),
                                               lambda p: prog(p * 0.85), cancelled)  # fmt: skip

            def synth(text: str, speed: float):
                base, rate = spoken[text.strip()]
                return media.stretch(base, rate, max(speed, 1.0)), rate

            synth_track(synth, rows, info.duration, d / "dub.wav", lambda p: prog(0.85 + p * 0.15), cancelled, pace, natural=True)
        else:
            synth_track(lambda text, speed: self.e.tts.synth(text, voice, speed), rows, info.duration, d / "dub.wav",
                        prog, cancelled, pace)  # fmt: skip
        done()

        # 5) mix ------------------------------------------------------------------------------
        prog, done = self._stage(j, "mix")
        mode = o.get("bg_mode", "auto")
        if mode == "auto":
            mode = "center" if a.channels >= 6 else "duck"
        if mode == "center" and a.channels < 6:
            mode = "duck"
        bg = None
        if mode == "separate":
            from .engines.separation import separate_background

            if config.UVR_MODEL.exists():
                bg = d / "bg.wav"
                separate_background(d / "orig.m4a", bg, info.duration, lambda p: prog(p * 0.8), cancelled)
            else:
                mode = "duck"
        j.bg_mode_used = mode
        media.mix_dub(mode, j.src, a.index, d / "orig.m4a", bg, d / "dub.wav", d / "dub.m4a", info.duration,
                      lambda p: prog((0.8 if bg else 0) + p * (0.2 if bg else 1)), cancelled)  # fmt: skip
        j.dub_ready = True
        done()
        if preview_thread:
            preview_thread.join()

    # ---------- export ----------
    def export(self, jid: str, fmt: str = "mkv", burn: bool = False) -> None:
        """Start an export in the background; progress and the result arrive as job events (job.export)."""
        j = self.jobs[jid]
        if j.export.get("status") == "running" or j.status in ("queued", "running"):
            raise RuntimeError("busy")
        fmt = "mp4" if fmt == "mp4" else "mkv"
        j.export = {"status": "running", "fmt": fmt, "burn": bool(burn), "progress": 0.0, "path": "", "error": ""}
        self._pub(j, force=True)
        threading.Thread(target=self._export, args=(j, fmt, bool(burn)), daemon=True, name="export").start()

    def _export(self, j: Job, fmt: str, burn: bool) -> None:
        def prog(p: float):
            j.export["progress"] = round(max(0.0, min(1.0, p)), 3)
            self._pub(j)

        out = None
        try:
            srcp = Path(j.src)
            dub = j.dir / "dub.m4a" if j.dub_ready and (j.dir / "dub.m4a").exists() else None
            if fmt == "mp4":
                out = _unique(srcp, f".hamzaban.{j.tgt_lang}.tv", ".mp4")
                srt = j.dir / "tgt.srt" if burn and (j.dir / "tgt.srt").exists() else None
                media.export_tv_mp4(j.src, media.probe(j.src), dub or (j.dir / "orig.m4a"), out,
                                    j.tgt_lang if dub else j.src_lang, srt, prog)  # fmt: skip
            else:
                out = _unique(srcp, f".hamzaban.{j.tgt_lang}", ".mkv")
                subs = []
                if (j.dir / "tgt.srt").exists():
                    subs.append((j.dir / "tgt.srt", j.tgt_lang, "Hamzaban translation"))
                if (j.dir / "src.srt").exists():
                    subs.append((j.dir / "src.srt", j.src_lang, "Original"))
                media.export_mkv(j.src, j.audio_stream, dub, subs, out, j.tgt_lang, j.src_lang, j.duration, prog)
            j.export_path = str(out)
            j.export.update(status="done", progress=1.0, path=str(out), size=out.stat().st_size)
        except Exception as ex:
            log.exception("export %s failed", j.id)
            if out is not None:
                out.unlink(missing_ok=True)
            j.export.update(status="error", error=str(ex)[:500])
        j.save()
        self._pub(j, force=True)


def _unique(srcp: Path, tag: str, ext: str) -> Path:
    out, k = srcp.with_name(f"{srcp.stem}{tag}{ext}"), 2
    while out.exists():
        out = srcp.with_name(f"{srcp.stem}{tag}.{k}{ext}")
        k += 1
    return out


# ------------------------------------------------------------------------------------------------
def synth_track(synth, rows: list[dict], duration: float, out: Path, prog, cancelled,
                pace: str = "normal", natural: bool = False) -> None:  # fmt: skip
    """Synthesize every translated line and place it at its original time, speeding up lines that are too long.

    A line that still does not fit runs past the next line's start; the following lines then start late and
    may speed up a little more (up to 1.5x) until the dub has caught up again.
    Lines are written sequentially (a running cursor) so memory stays small even for a 3-hour film.
    synth(text, speed) returns (audio, rate). natural=True: the voice already speaks at the pace's tempo
    (Gemini is told to speak slowly), so the preferred speed is 1.0 and only speed-ups are applied.
    """
    pref, cap = PACES.get(pace, PACES["normal"])
    if natural:
        pref = 1.0
    sr = None
    f = None
    cursor = 0  # samples written
    n = len(rows)
    try:
        for i, r in enumerate(rows):
            if cancelled():
                raise InterruptedError
            text = (r.get("tgt") or "").strip()
            if not text:
                continue
            nxt = rows[i + 1]["start"] if i + 1 < n else r["end"] + 2.0
            lag = max(0.0, cursor / sr - r["start"]) if sr else 0.0  # how late this line already starts
            slot = max(nxt - r["start"] - lag, 0.4)
            audio, rate = synth(text, pref)
            audio = _trim(audio, rate)
            dur = len(audio) / rate
            if dur > slot * 1.03:
                limit = min(1.5, cap + 0.1 * max(0.0, lag - 1.0))
                speed = min(pref * dur / slot, limit)
                if speed > pref * 1.02:
                    audio, rate = synth(text, speed)
                    audio = _trim(audio, rate)
            if f is None:
                sr = rate
                f = sf.SoundFile(str(out), "w", samplerate=sr, channels=1, subtype="PCM_16")
            start = max(int(r["start"] * sr), cursor)
            if start > cursor:
                f.write(np.zeros(start - cursor, np.float32))
            f.write(_fade(_level(audio), sr))
            cursor = start + len(audio)
            if i % 10 == 0:
                prog(i / max(n, 1))
        if f is None:
            sr = 22050
            f = sf.SoundFile(str(out), "w", samplerate=sr, channels=1, subtype="PCM_16")
        end = int(duration * sr)
        if end > cursor:
            f.write(np.zeros(end - cursor, np.float32))
    finally:
        if f is not None:
            f.close()
    prog(1.0)


def _trim(a: np.ndarray, sr: int, thr: float = 0.012, margin: float = 0.03) -> np.ndarray:
    idx = np.flatnonzero(np.abs(a) > thr)
    if len(idx) == 0:
        return a[:0]
    m = int(margin * sr)
    return a[max(idx[0] - m, 0) : min(idx[-1] + m, len(a))]


def _level(a: np.ndarray, peak: float = 0.85) -> np.ndarray:
    p = float(np.max(np.abs(a))) if len(a) else 0
    return a * (peak / p) if p > 1e-4 else a


def _fade(a: np.ndarray, sr: int, ms: float = 12) -> np.ndarray:
    n = min(int(sr * ms / 1000), len(a) // 2)
    if n > 0:
        ramp = np.linspace(0, 1, n, dtype=np.float32)
        a = a.copy()
        a[:n] *= ramp
        a[-n:] *= ramp[::-1]
    return a


def _ts(t: float, sep: str = ",") -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def write_srt(path: Path, items: list[tuple[float, float, str]]) -> None:
    out, k = [], 1
    for a, b, t in items:
        if t and t.strip():
            out.append(f"{k}\n{_ts(a)} --> {_ts(b)}\n{t.strip()}\n")
            k += 1
    path.write_text("\n".join(out), "utf-8-sig")


def _write_json(p: Path, data) -> None:
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    tmp.replace(p)
