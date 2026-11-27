"""Audio capture (microphone or system audio via WASAPI loopback) and playback, using PyAudioWPatch."""
from __future__ import annotations

import logging
import queue
import threading
from typing import Callable

import numpy as np

log = logging.getLogger("audio")

try:
    import pyaudiowpatch as pyaudio
except ImportError:  # non-Windows
    import pyaudio  # type: ignore


def _resample(x: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out or len(x) == 0:
        return x.astype(np.float32)
    try:
        import soxr

        return soxr.resample(x, sr_in, sr_out).astype(np.float32)
    except ImportError:
        n = int(round(len(x) * sr_out / sr_in))
        return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def list_devices() -> dict:
    pa = pyaudio.PyAudio()
    try:
        try:
            wasapi = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
        except OSError:
            wasapi = pa.get_default_host_api_info()
        inputs, outputs, loopbacks = [], [], []
        for i in range(pa.get_device_count()):
            d = pa.get_device_info_by_index(i)
            if d["hostApi"] != wasapi["index"]:
                continue
            item = {"id": i, "name": d["name"]}
            if d.get("isLoopbackDevice"):
                loopbacks.append(item)
            elif d["maxInputChannels"] > 0:
                inputs.append(item)
            elif d["maxOutputChannels"] > 0:
                outputs.append(item)
        def_in = wasapi.get("defaultInputDevice", -1)
        def_out = wasapi.get("defaultOutputDevice", -1)
        def_loop = None
        try:
            def_loop = pa.get_default_wasapi_loopback()["index"]
        except Exception:
            pass
        return {"inputs": inputs, "outputs": outputs, "loopbacks": loopbacks,
                "default_input": def_in, "default_output": def_out, "default_loopback": def_loop}  # fmt: skip
    finally:
        pa.terminate()


class FileCapture:
    """Plays an audio/video file into the pipeline at real-time speed (demos and tests without a microphone)."""

    def __init__(self, path: str, on_audio: Callable[[np.ndarray], None]):
        import subprocess

        from . import media

        media.require()
        self.name = path.replace("\\", "/").rsplit("/", 1)[-1]
        out = subprocess.run(
            [media.FFMPEG, "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
            capture_output=True, creationflags=media.NO_WINDOW, check=True,
        )  # fmt: skip
        self.audio = np.frombuffer(out.stdout, np.float32)
        self.on_audio = on_audio
        self._stop = threading.Event()
        threading.Thread(target=self._run, daemon=True, name="file-capture").start()

    def _run(self) -> None:
        import time

        step = 480  # 30 ms
        t0 = time.time()
        for k in range(0, len(self.audio), step):
            if self._stop.is_set():
                return
            self.on_audio(self.audio[k : k + step])
            delay = t0 + (k + step) / 16000 - time.time()
            if delay > 0:
                time.sleep(delay)
        self.on_audio(np.zeros(16000, np.float32))  # trailing silence closes the last sentence

    def close(self) -> None:
        self._stop.set()


class Capture:
    """Calls on_audio(float32 mono 16 kHz) from the PortAudio thread."""

    def __new__(cls, source: str, device, on_audio):
        if source == "file":
            return FileCapture(str(device), on_audio)
        return super().__new__(cls)

    def __init__(self, source: str, device: int | None, on_audio: Callable[[np.ndarray], None]):
        self.pa = pyaudio.PyAudio()
        if device is None:
            if source == "system":
                device = self.pa.get_default_wasapi_loopback()["index"]
            else:
                device = self.pa.get_host_api_info_by_type(pyaudio.paWASAPI)["defaultInputDevice"]
        info = self.pa.get_device_info_by_index(device)
        self.name = info["name"]
        self.rate = int(info["defaultSampleRate"])
        self.channels = max(1, min(int(info["maxInputChannels"]), 2))
        self.on_audio = on_audio

        def cb(in_data, frame_count, time_info, status):
            x = np.frombuffer(in_data, dtype=np.float32)
            if self.channels > 1:
                x = x.reshape(-1, self.channels).mean(axis=1)
            try:
                self.on_audio(_resample(x, self.rate, 16000))
            except Exception:  # never let an exception kill the audio thread
                log.exception("capture callback")
            return (None, pyaudio.paContinue)

        self.stream = self.pa.open(
            format=pyaudio.paFloat32,
            channels=self.channels,
            rate=self.rate,
            input=True,
            input_device_index=device,
            frames_per_buffer=int(self.rate * 0.03),
            stream_callback=cb,
        )
        log.info("capturing from %s @ %d Hz x%d", self.name, self.rate, self.channels)

    def close(self) -> None:
        try:
            self.stream.stop_stream()
            self.stream.close()
        finally:
            self.pa.terminate()


class Player:
    """Plays queued mono clips back-to-back on an output device, in its own thread."""

    def __init__(self, device: int | None = None, on_start: Callable[[dict], None] | None = None):
        self.pa = pyaudio.PyAudio()
        if device is None:
            device = self.pa.get_host_api_info_by_type(pyaudio.paWASAPI)["defaultOutputDevice"]
        info = self.pa.get_device_info_by_index(device)
        self.rate = int(info["defaultSampleRate"])
        self.channels = max(1, min(int(info["maxOutputChannels"]), 2))
        self.stream = self.pa.open(format=pyaudio.paFloat32, channels=self.channels, rate=self.rate,
                                   output=True, output_device_index=device)  # fmt: skip
        self.q: queue.Queue = queue.Queue()
        self.playing = threading.Event()
        self.on_start = on_start
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="player")
        self.thread.start()

    def pending(self) -> int:
        return self.q.qsize() + (1 if self.playing.is_set() else 0)

    def queued_seconds(self) -> float:
        """How long until everything already queued has finished playing."""
        import time

        return max(0.0, getattr(self, "_busy_until", 0.0) - time.time())

    def play(self, samples: np.ndarray, sr: int, meta: dict | None = None) -> None:
        import time

        self._busy_until = max(time.time(), getattr(self, "_busy_until", 0.0)) + len(samples) / sr
        self.q.put((samples, sr, meta or {}))

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                samples, sr, meta = self.q.get(timeout=0.2)
            except queue.Empty:
                continue
            self.playing.set()
            if self.on_start:
                self.on_start(meta)
            x = _resample(samples, sr, self.rate)
            if self.channels == 2:
                x = np.repeat(x[:, None], 2, axis=1).ravel()
            data = x.astype(np.float32).tobytes()
            step = 4096 * 4 * self.channels
            for k in range(0, len(data), step):
                if self._stop.is_set():
                    break
                self.stream.write(data[k : k + step])
            self.playing.clear()

    def clear(self) -> None:
        while not self.q.empty():
            try:
                self.q.get_nowait()
            except queue.Empty:
                break

    def close(self) -> None:
        self._stop.set()
        self.thread.join(2)
        try:
            self.stream.stop_stream()
            self.stream.close()
        finally:
            self.pa.terminate()
