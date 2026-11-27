"""Streaming voice-activity detection (Silero via sherpa-onnx) for live mode.

Silence threshold is short (~0.35 s) so sentences are cut at the natural micro-pauses of fluent speech,
and max_speech forces a cut when someone never pauses.
"""
from __future__ import annotations

import numpy as np

from .. import config

SR = 16000


class StreamingVAD:
    def __init__(self, min_silence: float = 0.35, max_speech: float = 9.0, threshold: float = 0.5):
        import sherpa_onnx

        cfg = sherpa_onnx.VadModelConfig()
        cfg.silero_vad.model = str(config.VAD_MODEL)
        cfg.silero_vad.threshold = threshold
        cfg.silero_vad.min_silence_duration = min_silence
        cfg.silero_vad.min_speech_duration = 0.25
        cfg.silero_vad.max_speech_duration = max_speech
        cfg.silero_vad.window_size = 512
        cfg.sample_rate = SR
        cfg.num_threads = 1
        self.window = 512
        self.vad = sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=60)
        self._buf = np.zeros(0, np.float32)

    def accept(self, samples: np.ndarray) -> list[tuple[float, np.ndarray]]:
        """Feed 16 kHz mono float32; returns finished speech segments as (start_sec, samples)."""
        self._buf = np.concatenate([self._buf, samples.astype(np.float32)])
        out = []
        while len(self._buf) >= self.window:
            self.vad.accept_waveform(self._buf[: self.window])
            self._buf = self._buf[self.window :]
            while not self.vad.empty():
                seg = self.vad.front
                out.append((seg.start / SR, np.asarray(seg.samples, np.float32)))
                self.vad.pop()
        return out

    def is_speech(self) -> bool:
        return self.vad.is_speech_detected()

    def flush(self) -> list[tuple[float, np.ndarray]]:
        self.vad.flush()
        out = []
        while not self.vad.empty():
            seg = self.vad.front
            out.append((seg.start / SR, np.asarray(seg.samples, np.float32)))
            self.vad.pop()
        return out
