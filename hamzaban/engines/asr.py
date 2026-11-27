"""Speech-to-text with faster-whisper (CTranslate2).

* Persian uses the Nava fine-tune when it is installed, everything else uses whisper-large-v3-turbo.
* Only one model stays loaded at a time so it fits next to the translator on a 4 GB GPU.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Callable, Iterable

import numpy as np

from .. import config, gpu

log = logging.getLogger("asr")

END_PUNCT = (".", "?", "!", "؟", "…", "。", "！", "？")
SOFT_PUNCT = (",", "،", ";", "؛", ":", "—", "-")


@dataclass
class Line:
    start: float
    end: float
    text: str


class ASR:
    def __init__(self, use_gpu: bool = True):
        self.use_gpu = use_gpu
        self._lock = threading.RLock()
        self._name: str | None = None
        self._model = None
        self.device = ""  # set once a model is loaded

    # ---------- model management ----------
    def model_name_for(self, lang: str | None) -> str:
        if lang == "fa" and (config.ASR_MODELS["nava"] / "model.bin").exists():
            return "nava"
        return "turbo"

    def available(self) -> dict[str, bool]:
        return {k: (p / "model.bin").exists() for k, p in config.ASR_MODELS.items()}

    def _get(self, name: str):
        from faster_whisper import WhisperModel

        with self._lock:
            if self._name == name and self._model is not None:
                return self._model
            self._model = None  # free the previous one first
            path = str(config.ASR_MODELS[name])
            if self.use_gpu and gpu.cuda_device_count() > 0:
                try:
                    self._model = WhisperModel(path, device="cuda", compute_type="int8_float16")
                    self.device = "cuda"
                except Exception as e:  # missing DLLs, out of memory, ...
                    log.warning("GPU load failed (%s), falling back to CPU", e)
            if self._model is None:
                self._model = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=6)
                self.device = "cpu"
            self._name = name
            log.info("loaded ASR model %s on %s", name, self.device)
            return self._model

    def unload(self) -> None:
        with self._lock:
            self._model, self._name = None, None

    # ---------- live: one short chunk ----------
    def transcribe_chunk(self, audio16k: np.ndarray, lang: str | None) -> str:
        model = self._get(self.model_name_for(lang))
        with self._lock:
            segs, _ = model.transcribe(
                audio16k.astype(np.float32),
                language=lang,
                beam_size=2,
                condition_on_previous_text=False,
                without_timestamps=True,
                vad_filter=False,
            )
            text = " ".join(s.text.strip() for s in segs).strip()
        return _drop_hallucination(text)

    # ---------- movie: a whole file ----------
    def transcribe_file(
        self,
        wav_path: str,
        lang: str | None,
        duration: float,
        progress: Callable[[float], None] | None = None,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> tuple[list[Line], str]:
        model = self._get(self.model_name_for(lang))
        # Read the 16 kHz mono WAV ourselves: faster-whisper's own decoder (PyAV) breaks with newer PyAV releases.
        import soundfile as sf

        audio, sr = sf.read(wav_path, dtype="float32", always_2d=False)
        if sr != 16000:
            raise RuntimeError(f"expected 16 kHz audio, got {sr}")
        if self._name == "nava":
            # Fine-tuned models give poor word timestamps and no punctuation: cut at real pauses instead.
            return self._transcribe_by_pauses(model, audio, lang, duration, progress, cancelled)
        with self._lock:
            kw = dict(
                language=lang,
                word_timestamps=True,
                condition_on_previous_text=False,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 400},
            )
            try:
                if self.device == "cuda":
                    from faster_whisper import BatchedInferencePipeline

                    segs, info = BatchedInferencePipeline(model=model).transcribe(audio, batch_size=4, **kw)
                else:
                    segs, info = model.transcribe(audio, beam_size=5, **kw)
                words, plain = [], []
                for s in segs:
                    if cancelled():
                        raise InterruptedError
                    if s.words:
                        words.extend(s.words)
                    else:
                        plain.append(Line(s.start, s.end, s.text.strip()))
                    if progress and duration:
                        progress(min(s.end / duration, 1.0))
            except InterruptedError:
                raise
        lines = split_lines(words) if words else plain
        lines = [ln for ln in lines if _keep(ln.text)]
        return lines, info.language


    def _transcribe_by_pauses(self, model, audio, lang, duration, progress, cancelled) -> tuple[list[Line], str]:
        clips = pause_clips(audio)
        if not clips:
            return [], lang or ""
        lines: list[Line] = []
        with self._lock:
            if self.device == "cuda":
                from faster_whisper import BatchedInferencePipeline

                segs, info = BatchedInferencePipeline(model=model).transcribe(
                    audio, language=lang, batch_size=8, without_timestamps=True, condition_on_previous_text=False,
                    clip_timestamps=[{"start": a, "end": b} for a, b in clips],
                )  # fmt: skip
                it = segs
            else:
                info, it = None, None
            if it is not None:
                for s in it:
                    if cancelled():
                        raise InterruptedError
                    lines.append(Line(s.start, s.end, s.text.strip()))
                    if progress and duration:
                        progress(min(s.end / duration, 1.0))
            else:  # CPU: one clip at a time
                for k, (a, b) in enumerate(clips):
                    if cancelled():
                        raise InterruptedError
                    segs, info = model.transcribe(audio[int(a * 16000) : int(b * 16000)], language=lang, beam_size=3,
                                                  without_timestamps=True, condition_on_previous_text=False)  # fmt: skip
                    lines.append(Line(a, b, " ".join(s.text.strip() for s in segs)))
                    if progress:
                        progress((k + 1) / len(clips))
        lines = [ln for ln in lines if _keep(ln.text) and not _drop_hallucination_long(ln.text)]
        return lines, (info.language if info else lang or "")


def pause_clips(audio: np.ndarray, sr: int = 16000) -> list[tuple[float, float]]:
    """Speech regions (seconds) separated at pauses, each at most ~7 s, using Silero VAD."""
    from .vad import StreamingVAD

    vad = StreamingVAD(min_silence=0.3, max_speech=7.0)
    regions: list[tuple[float, float]] = []
    step = sr * 30
    for k in range(0, len(audio), step):
        for start, seg in vad.accept(audio[k : k + step]):
            regions.append((start, start + len(seg) / sr))
    for start, seg in vad.flush():
        regions.append((start, start + len(seg) / sr))
    # pad slightly, and merge fragments that are very close and short
    out: list[tuple[float, float]] = []
    for a, b in regions:
        a, b = max(0.0, a - 0.15), b + 0.15
        if out and a - out[-1][1] < 0.15 and (b - out[-1][0]) < 4.0:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def _drop_hallucination_long(text: str) -> bool:
    return _drop_hallucination(text) == "" and bool(text.strip())


def split_lines(words: Iterable, max_dur: float = 6.5, max_chars: int = 84, gap: float = 0.7) -> list[Line]:
    """Turn word timestamps into subtitle-sized lines that end on sentence boundaries when possible."""
    lines: list[Line] = []
    cur: list = []

    def flush(upto: int | None = None):
        nonlocal cur
        part = cur if upto is None else cur[:upto]
        rest = [] if upto is None else cur[upto:]
        if part:
            text = "".join(w.word for w in part).strip()
            if text:
                lines.append(Line(part[0].start, part[-1].end, text))
        cur = rest

    for w in words:
        if cur and w.start - cur[-1].end > gap:
            flush()
        cur.append(w)
        text = "".join(x.word for x in cur).strip()
        dur = cur[-1].end - cur[0].start
        if w.word.strip().endswith(END_PUNCT) and dur > 0.8:
            flush()
        elif dur > max_dur or len(text) > max_chars:
            # prefer cutting after the last comma-like word in the second half
            cut = None
            for i in range(len(cur) - 1, len(cur) // 2, -1):
                if cur[i - 1].word.strip().endswith(SOFT_PUNCT):
                    cut = i
                    break
            flush(cut if cut else len(cur) - 1 if len(cur) > 1 else None)
    flush()
    return lines


_NOISE = {"", "...", "♪", "♪♪", "[music]", "(music)", "[موسیقی]"}
_HALLUCINATIONS = (
    "thank you for watching",
    "thanks for watching",
    "subscribe",
    "زیرنویس",
    "ممنون که تماشا",
    "amara.org",
)


def _keep(text: str) -> bool:
    t = text.strip().lower()
    if t in _NOISE or all(c in "♪♫-–—.…[]() " for c in t):
        return False
    return True


def _drop_hallucination(text: str) -> str:
    low = text.lower()
    if any(h in low for h in _HALLUCINATIONS) and len(text) < 60:
        return ""
    return text if _keep(text) else ""
