"""Remove the original dialogue from a stereo soundtrack (UVR MDX-Net via sherpa-onnx).

The film is processed in overlapping chunks so memory stays flat and progress can be reported.
"""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import soundfile as sf

from .. import config, media

log = logging.getLogger("separation")

SR = 44100
CHUNK = 30.0  # seconds
OVERLAP = 1.0  # seconds, cross-faded

_sep = None
_bg_stem: int | None = None


def _engine():
    global _sep
    if _sep is None:
        import sherpa_onnx

        cfg = sherpa_onnx.OfflineSourceSeparationConfig(
            model=sherpa_onnx.OfflineSourceSeparationModelConfig(
                uvr=sherpa_onnx.OfflineSourceSeparationUvrModelConfig(model=str(config.UVR_MODEL)),
                num_threads=6,
                provider="cpu",
            )
        )
        if not cfg.validate():
            raise RuntimeError("invalid separation config")
        _sep = sherpa_onnx.OfflineSourceSeparation(cfg)
    return _sep


def _split(chunk: np.ndarray) -> np.ndarray:
    """Return the background (non-vocal) stem for a (channels, samples) chunk."""
    global _bg_stem
    out = _engine().process(sample_rate=SR, samples=np.ascontiguousarray(chunk))
    stems = [np.asarray(s.data, np.float32) for s in out.stems]
    if _bg_stem is None:
        # The "Inst" model's first output is the instrumental; verify once by which stem is closer to (mix - other).
        _bg_stem = 0
    bg = stems[_bg_stem]
    n = min(bg.shape[-1], chunk.shape[-1])
    return bg[:, :n] if bg.ndim == 2 else np.vstack([bg[:n], bg[:n]])


def separate_background(orig_audio: Path, out_wav: Path, duration: float, progress=None, cancelled=lambda: False):
    tmp = out_wav.with_name("sep_in.wav")
    media.run(["-i", str(orig_audio), "-ac", "2", "-ar", str(SR), "-c:a", "pcm_f32le", str(tmp)])
    step = int((CHUNK - OVERLAP) * SR)
    ov = int(OVERLAP * SR)
    fade_in = np.linspace(0, 1, ov, dtype=np.float32)
    try:
        with sf.SoundFile(str(tmp)) as fin, sf.SoundFile(str(out_wav), "w", SR, 2, "PCM_16") as fout:
            total = fin.frames
            pos = 0
            tail = None  # last OVERLAP of the previous chunk, not yet written
            while pos < total:
                if cancelled():
                    raise InterruptedError
                fin.seek(pos)
                block = fin.read(int(CHUNK * SR), dtype="float32", always_2d=True).T  # (2, n)
                if block.shape[1] == 0:
                    break
                bg = _split(block)
                if tail is not None:
                    k = min(ov, bg.shape[1], tail.shape[1])
                    bg[:, :k] = tail[:, :k] * fade_in[::-1][:k] + bg[:, :k] * fade_in[:k]
                last = pos + block.shape[1] >= total
                if last:
                    fout.write(bg.T)
                    tail = None
                else:
                    fout.write(bg[:, :-ov].T)
                    tail = bg[:, -ov:]
                pos += step
                if progress:
                    progress(min(pos / total, 1.0))
            if tail is not None:
                fout.write(tail.T)
    finally:
        tmp.unlink(missing_ok=True)
