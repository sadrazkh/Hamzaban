"""Text-to-speech with sherpa-onnx (Piper / VITS voices), CPU only and fast enough for live use."""
from __future__ import annotations

import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .. import config

log = logging.getLogger("tts")

# Friendly labels for the voices download_models.py fetches
VOICE_LABELS = {  # id prefix -> (Persian name, English name, gender)
    "fa_IR-amir": ("امیر", "Amir", "m"),
    "fa_IR-gyro": ("جایرو", "Gyro", "m"),
    "fa_IR-ganji": ("گنجی", "Ganji", "m"),
    "fa-haaniye": ("هانیه", "Haaniye", "f"),
    "en_US-lessac": ("Lessac", "Lessac", "f"),
    "en_US-amy": ("Amy", "Amy", "f"),
}


@dataclass
class Voice:
    id: str
    lang: str
    label: str
    label_en: str
    gender: str
    model: Path
    tokens: Path
    data_dir: Path | None


def discover_voices() -> list[Voice]:
    voices: list[Voice] = []
    if not config.TTS_DIR.exists():
        return voices
    for d in sorted(config.TTS_DIR.iterdir()):
        if not d.is_dir():
            continue
        onnx = [p for p in d.glob("*.onnx")]
        tokens = d / "tokens.txt"
        if not onnx or not tokens.exists():
            continue
        vid = d.name.removeprefix("vits-piper-").removeprefix("vits-")
        lang = vid.split("_")[0].split("-")[0]
        label, label_en, gender = next((v for k, v in VOICE_LABELS.items() if vid.startswith(k)), (vid, vid, ""))
        data_dir = d / "espeak-ng-data"
        voices.append(Voice(vid, lang, label, label_en, gender, onnx[0], tokens, data_dir if data_dir.exists() else None))
    return voices


class TTS:
    def __init__(self, threads: int = 4):
        self.threads = threads
        self.voices = {v.id: v for v in discover_voices()}
        self._engines: dict[str, object] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._glock = threading.Lock()

    def refresh(self) -> None:
        self.voices = {v.id: v for v in discover_voices()}

    def forget(self) -> None:
        """Drop loaded engines (before deleting voice files)."""
        with self._glock:
            self._engines.clear()
            self._locks.clear()

    def voices_for(self, lang: str) -> list[Voice]:
        return [v for v in self.voices.values() if v.lang == lang]

    def default_voice(self, lang: str) -> str | None:
        rank = {"high": 0, "medium": 1, "low": 2, "x_low": 3}
        vs = sorted(self.voices_for(lang), key=lambda v: (rank.get(v.id.rsplit("-", 1)[-1], 1), v.id))
        return vs[0].id if vs else None

    def _engine(self, vid: str):
        import sherpa_onnx

        with self._glock:
            if vid in self._engines:
                return self._engines[vid], self._locks[vid]
            v = self.voices[vid]
            vits = sherpa_onnx.OfflineTtsVitsModelConfig(
                model=str(v.model),
                lexicon="",
                tokens=str(v.tokens),
                data_dir=str(v.data_dir) if v.data_dir else "",
            )
            cfg = sherpa_onnx.OfflineTtsConfig(
                model=sherpa_onnx.OfflineTtsModelConfig(vits=vits, provider="cpu", num_threads=self.threads),
                max_num_sentences=2,
            )
            if not cfg.validate():
                raise RuntimeError(f"invalid TTS config for {vid}")
            eng = sherpa_onnx.OfflineTts(cfg)
            self._engines[vid] = eng
            self._locks[vid] = threading.Lock()
            log.info("loaded voice %s", vid)
            return eng, self._locks[vid]

    def synth(self, text: str, vid: str, speed: float = 1.0) -> tuple[np.ndarray, int]:
        text = normalize(text, self.voices[vid].lang)
        if not text:
            return np.zeros(0, np.float32), 22050
        eng, lock = self._engine(vid)
        with lock:
            audio = eng.generate(text, sid=0, speed=float(speed))
        return np.asarray(audio.samples, dtype=np.float32), int(audio.sample_rate)


_FA_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize(text: str, lang: str) -> str:
    t = re.sub(r"[\[\(][^\]\)]{0,40}[\]\)]", " ", text)  # [music], (laughs)
    t = re.sub(r"[♪♫*_#<>{}|]", " ", t)
    if lang == "fa":
        t = t.translate(_FA_DIGITS)
    return re.sub(r"\s+", " ", t).strip()
