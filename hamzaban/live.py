"""Live mode: capture -> VAD sentence cutting -> STT -> translate -> TTS -> playback, all overlapping.

  [capture cb] -> audio_q -> [vad thread] -> seg_q -> [asr thread] -> mt_q -> [mt thread] -> tts_q -> [tts thread] -> Player

While sentence N is being dubbed, sentence N+1 is already being recognized/translated.
Playback speeds up a little when a backlog builds so the dub never drifts far behind the speaker.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
from dataclasses import dataclass, field

import numpy as np

from . import config
from .audio_io import Capture, Player
from .engines.vad import StreamingVAD

log = logging.getLogger("live")


@dataclass
class Utterance:
    id: int
    t_end: float  # wall-clock time the speaker finished the sentence
    audio: np.ndarray
    src: str = ""
    tgt: str = ""
    times: dict = field(default_factory=dict)


class LiveSession:
    def __init__(self, engines, publish, opts: dict):
        self.e = engines
        self.publish = publish
        self.o = opts
        self.src = opts.get("src_lang") or None
        self.tgt = opts.get("tgt_lang", "en")
        self.voice = opts.get("voice") or self.e.tts.default_voice(self.tgt)
        self.dub = bool(opts.get("dub", True)) and self.voice in self.e.tts.voices
        self.half_duplex = bool(opts.get("half_duplex", True))
        self.stop_evt = threading.Event()
        self.audio_q: queue.Queue = queue.Queue()
        self.seg_q: queue.Queue = queue.Queue()
        self.mt_q: queue.Queue = queue.Queue()
        self.tts_q: queue.Queue = queue.Queue()
        self._n = 0
        self._level_t = 0.0
        self.capture: Capture | None = None
        self.player: Player | None = None
        self.threads: list[threading.Thread] = []

    # ---------- lifecycle ----------
    def start(self) -> None:
        self.e.mt.warm()
        # load the speech model and the voice now, so the first sentence is as fast as the rest
        self.e.asr._get(self.e.asr.model_name_for(self.src))
        if self.dub:
            self.e.tts.synth("ok", self.voice)
        if self.dub:
            self.player = Player(self.o.get("output"), on_start=self._on_play)
        self.vad = StreamingVAD()
        for fn in (self._vad_loop, self._asr_loop, self._mt_loop, self._tts_loop):
            t = threading.Thread(target=self._guard(fn), daemon=True, name=fn.__name__)
            t.start()
            self.threads.append(t)
        self.capture = Capture(self.o.get("source", "mic"), self.o.get("input"), self.audio_q.put)
        self.publish({"type": "live_state", "running": True, "device": self.capture.name, "dub": self.dub,
                      "voice": self.voice, "src_lang": self.src, "tgt_lang": self.tgt})  # fmt: skip

    def stop(self) -> None:
        self.stop_evt.set()
        if self.capture:
            self.capture.close()
        for t in self.threads:
            t.join(3)
        if self.player:
            self.player.close()
        self.publish({"type": "live_state", "running": False})

    def _guard(self, fn):
        def run():
            try:
                fn()
            except Exception as ex:
                log.exception("live worker crashed")
                self.publish({"type": "live_error", "error": str(ex)})

        return run

    # ---------- workers ----------
    def _vad_loop(self) -> None:
        while not self.stop_evt.is_set():
            try:
                x = self.audio_q.get(timeout=0.2)
            except queue.Empty:
                continue
            now = time.time()
            if now - self._level_t > 0.07:
                self._level_t = now
                self.publish({"type": "live_level", "rms": float(np.sqrt(np.mean(x * x))) if len(x) else 0.0,
                              "speech": self.vad.is_speech()})  # fmt: skip
            # Half duplex: ignore the mic while our own dub is playing so it does not re-translate itself.
            if self.half_duplex and self.o.get("source", "mic") == "mic" and self.player and self.player.playing.is_set():
                x = np.zeros_like(x)
            for _start, seg in self.vad.accept(x):
                if len(seg) < 16000 * 0.35:
                    continue
                self._n += 1
                u = Utterance(self._n, time.time(), seg)
                self.seg_q.put(u)
                self.publish({"type": "live_seg", "id": u.id, "stage": "heard", "dur": round(len(seg) / 16000, 2)})

    def _asr_loop(self) -> None:
        while not self.stop_evt.is_set():
            try:
                u: Utterance = self.seg_q.get(timeout=0.2)
            except queue.Empty:
                continue
            u.src = self.e.asr.transcribe_chunk(u.audio, self.src)
            u.times["asr"] = round(time.time() - u.t_end, 2)
            if not u.src:
                self.publish({"type": "live_seg", "id": u.id, "stage": "empty"})
                continue
            self.publish({"type": "live_seg", "id": u.id, "stage": "text", "src": u.src, "t": u.times["asr"]})
            self.mt_q.put(u)

    def _mt_loop(self) -> None:
        from .engines.mt import looks_like_echo

        history: list[str] = []
        done: list[str] = []
        while not self.stop_evt.is_set():
            try:
                u: Utterance = self.mt_q.get(timeout=0.2)
            except queue.Empty:
                continue
            ctx = (history[-2:] or None) if config.TRANSLATE_WITH_CONTEXT else None
            u.tgt = self.e.mt.translate(u.src, self.src, self.tgt, ctx)
            if ctx and looks_like_echo(u.tgt, u.src, done[-2:], history[-2:]):
                u.tgt = self.e.mt.translate(u.src, self.src, self.tgt, None)
            history.append(u.src)
            done.append(u.tgt)
            u.times["mt"] = round(time.time() - u.t_end, 2)
            self.publish({"type": "live_seg", "id": u.id, "stage": "translated", "tgt": u.tgt, "t": u.times["mt"]})
            if self.dub and u.tgt:
                self.tts_q.put(u)

    def _tts_loop(self) -> None:
        while not self.stop_evt.is_set():
            try:
                u: Utterance = self.tts_q.get(timeout=0.2)
            except queue.Empty:
                continue
            backlog = self.tts_q.qsize() + (self.player.pending() if self.player else 0)
            # how long after the speaker finished this sentence its dub will start; speed up as that grows,
            # so a translation that is consistently longer than the original does not drift further and further behind
            lag = (time.time() - u.t_end) + (self.player.queued_seconds() if self.player else 0.0)
            speed = min(1.0 + 0.12 * backlog + 0.1 * max(0.0, lag - 1.5), 1.35)
            audio, sr = self.e.tts.synth(u.tgt, self.voice, speed)
            u.times["tts"] = round(time.time() - u.t_end, 2)
            if self.player and len(audio):
                self.player.play(audio, sr, {"id": u.id, "t": u.times["tts"], "speed": speed})

    def _on_play(self, meta: dict) -> None:
        self.publish({"type": "live_seg", "id": meta.get("id"), "stage": "speaking", "t": meta.get("t"),
                      "speed": round(meta.get("speed", 1), 2)})  # fmt: skip
