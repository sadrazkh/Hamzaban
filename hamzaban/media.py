"""ffmpeg / ffprobe helpers: probing, audio extraction, browser-playable preview, mixing, export."""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")

BROWSER_VCODECS = {"h264", "vp8", "vp9", "av1"}
BROWSER_CONTAINERS = {".mp4", ".m4v", ".webm", ".mov"}
ISO639_2 = {"fa": "per", "en": "eng", "ar": "ara", "tr": "tur", "fr": "fre", "de": "ger", "es": "spa",
            "it": "ita", "pt": "por", "ru": "rus", "uk": "ukr", "ja": "jpn", "ko": "kor", "zh": "chi",
            "hi": "hin", "ur": "urd", "nl": "dut", "pl": "pol", "he": "heb"}  # fmt: skip


class FFmpegMissing(RuntimeError):
    pass


def require() -> None:
    if not FFMPEG or not FFPROBE:
        raise FFmpegMissing("ffmpeg / ffprobe not found in PATH (winget install Gyan.FFmpeg)")


@dataclass
class AudioStream:
    index: int  # index among audio streams (for -map 0:a:N)
    codec: str
    channels: int
    lang: str
    title: str
    default: bool


@dataclass
class MediaInfo:
    duration: float
    vcodec: str | None
    width: int
    height: int
    audio: list[AudioStream] = field(default_factory=list)
    pix_fmt: str = ""
    vprofile: str = ""


def probe(path: str | Path) -> MediaInfo:
    require()
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=NO_WINDOW,
    )
    if out.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {out.stderr.strip()[:300]}")
    d = json.loads(out.stdout)
    dur = float(d.get("format", {}).get("duration") or 0)
    v = next((s for s in d["streams"] if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    auds = [s for s in d["streams"] if s["codec_type"] == "audio"]
    audio = [
        AudioStream(
            i,
            s.get("codec_name", "?"),
            int(s.get("channels") or 2),
            (s.get("tags") or {}).get("language", ""),
            (s.get("tags") or {}).get("title", ""),
            bool(s.get("disposition", {}).get("default")),
        )
        for i, s in enumerate(auds)
    ]
    if not dur:
        dur = max((float(s.get("duration") or 0) for s in d["streams"]), default=0)
    return MediaInfo(dur, v.get("codec_name") if v else None, int(v.get("width", 0)) if v else 0,
                     int(v.get("height", 0)) if v else 0, audio,
                     (v or {}).get("pix_fmt", ""), (v or {}).get("profile", ""))  # fmt: skip


def pick_audio(info: MediaInfo, lang: str | None) -> AudioStream | None:
    if not info.audio:
        return None
    if lang and lang != "auto":
        code3 = ISO639_2.get(lang, lang)
        for a in info.audio:
            if a.lang.lower() in (lang, code3, "fas" if lang == "fa" else code3):
                return a
    return next((a for a in info.audio if a.default), info.audio[0])


def playable_directly(path: str | Path, info: MediaInfo) -> bool:
    return Path(path).suffix.lower() in BROWSER_CONTAINERS and (info.vcodec in BROWSER_VCODECS)


def run(args: list[str], duration: float = 0, progress: Callable[[float], None] | None = None,
        cancelled: Callable[[], bool] = lambda: False, cwd: Path | None = None) -> None:  # fmt: skip
    """Run ffmpeg with machine-readable progress."""
    require()
    cmd = [FFMPEG, "-hide_banner", "-nostdin", "-y", "-loglevel", "error", "-progress", "pipe:1", "-nostats", *args]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=cwd,
                         encoding="utf-8", errors="replace", creationflags=NO_WINDOW)  # fmt: skip
    assert p.stdout
    for line in p.stdout:
        if cancelled():
            p.kill()
            raise InterruptedError
        if line.startswith("out_time_us=") and duration and progress:
            try:
                progress(min(int(line.split("=")[1]) / 1e6 / duration, 1.0))
            except ValueError:
                pass
    p.wait()
    if p.returncode != 0:
        err = p.stderr.read() if p.stderr else ""
        raise RuntimeError(f"ffmpeg failed: {err.strip()[-600:]}")


def extract_audio(src: str, stream: int, asr_wav: Path, orig_m4a: Path, duration: float, progress=None, cancelled=lambda: False):
    """One pass: 16 kHz mono WAV for speech recognition + 48 kHz stereo AAC for playback."""
    run(
        ["-i", src,
         "-map", f"0:a:{stream}", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(asr_wav),
         "-map", f"0:a:{stream}", "-ac", "2", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(orig_m4a)],
        duration, progress, cancelled,
    )  # fmt: skip


def has_nvenc() -> bool:
    require()
    out = subprocess.run([FFMPEG, "-hide_banner", "-encoders"], capture_output=True, text=True, creationflags=NO_WINDOW)
    return "h264_nvenc" in out.stdout


def make_preview(src: str, out: Path, info: MediaInfo, progress=None, cancelled=lambda: False) -> None:
    """Video-only MP4 the embedded browser can play (audio is served separately)."""
    if info.vcodec == "h264":
        run(["-i", src, "-map", "0:v:0", "-c:v", "copy", "-an", "-sn", "-movflags", "+faststart", str(out)],
            info.duration, progress, cancelled)  # fmt: skip
        return
    scale = ["-vf", "scale=-2:'min(1080,ih)'"]
    if has_nvenc():
        try:
            run(["-hwaccel", "auto", "-i", src, "-map", "0:v:0", *scale, "-c:v", "h264_nvenc", "-preset", "p4",
                 "-cq", "23", "-pix_fmt", "yuv420p", "-an", "-sn", "-movflags", "+faststart", str(out)],
                info.duration, progress, cancelled)  # fmt: skip
            return
        except RuntimeError:
            pass
    run(["-i", src, "-map", "0:v:0", *scale, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-pix_fmt", "yuv420p", "-an", "-sn", "-movflags", "+faststart", str(out)],
        info.duration, progress, cancelled)  # fmt: skip


def mix_dub(bg_mode: str, src: str, stream: int, orig_m4a: Path, bg_wav: Path | None, dub_wav: Path,
            out: Path, duration: float, progress=None, cancelled=lambda: False) -> None:  # fmt: skip
    """Mix the synthesized speech over a background track.

    center   : 5.1+ source; dialogue lives in the center channel, so drop it -> clean music/effects.
    separate : background stem produced by the vocal-separation model.
    duck     : original stereo, automatically lowered whenever the dub speaks (voice-over style).
    """
    dub = "[1:a]aresample=48000,aformat=channel_layouts=mono,pan=stereo|c0=c0|c1=c0"
    if bg_mode == "center":
        inputs = ["-i", src, "-i", str(dub_wav)]
        fc = (f"[0:a:{stream}]pan=stereo|c0=0.45*c0+0.32*c4+0.22*c3|c1=0.45*c1+0.32*c5+0.22*c3,aresample=48000[bg];"
              f"{dub}[dub];[bg][dub]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]")  # fmt: skip
    elif bg_mode == "separate" and bg_wav:
        inputs = ["-i", str(bg_wav), "-i", str(dub_wav)]
        fc = (f"[0:a]aresample=48000,aformat=channel_layouts=stereo[bg];"
              f"{dub}[dub];[bg][dub]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]")
    else:
        inputs = ["-i", str(orig_m4a), "-i", str(dub_wav)]
        fc = (f"[0:a]aresample=48000,aformat=channel_layouts=stereo[bg0];"
              f"{dub},asplit=2[dub][sc];"
              f"[bg0][sc]sidechaincompress=threshold=0.012:ratio=14:attack=12:release=380:makeup=1[bg];"
              f"[bg][dub]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[out]")
    run([*inputs, "-filter_complex", fc, "-map", "[out]", "-c:a", "aac", "-b:a", "192k", str(out)],
        duration, progress, cancelled)  # fmt: skip


def export_mkv(src: str, stream: int, dub_m4a: Path | None, subs: list[tuple[Path, str, str]], out: Path,
               tgt_lang: str, src_lang: str, duration: float, progress=None) -> None:  # fmt: skip
    """MKV with: original video, dub track (default), original audio, and subtitle tracks."""
    args = ["-i", src]
    maps = ["-map", "0:v:0"]
    meta: list[str] = []
    ai = 0
    if dub_m4a and dub_m4a.exists():
        args += ["-i", str(dub_m4a)]
        maps += ["-map", "1:a:0"]
        meta += [f"-metadata:s:a:{ai}", f"language={ISO639_2.get(tgt_lang, tgt_lang)}",
                 f"-metadata:s:a:{ai}", "title=Hamzaban dub", f"-disposition:a:{ai}", "default"]  # fmt: skip
        ai += 1
    maps += ["-map", f"0:a:{stream}"]
    meta += [f"-metadata:s:a:{ai}", f"language={ISO639_2.get(src_lang, src_lang or 'und')}",
             f"-metadata:s:a:{ai}", "title=Original", f"-disposition:a:{ai}", "0" if ai else "default"]  # fmt: skip
    base = len([a for a in args if a == "-i"])
    for j, (path, lang, title) in enumerate(subs):
        args += ["-i", str(path)]
        maps += ["-map", f"{base + j}:0"]
        meta += [f"-metadata:s:s:{j}", f"language={ISO639_2.get(lang, lang)}", f"-metadata:s:s:{j}", f"title={title}"]
    run([*args, *maps, "-c:v", "copy", "-c:a", "copy", "-c:s", "srt", *meta, str(out)], duration, progress)


TV_H264_PROFILES = {"Baseline", "Constrained Baseline", "Main", "High"}


def tv_needs_encode(info: MediaInfo) -> bool:
    """Plain 8-bit H.264 up to 1080p plays on almost every TV; anything else is re-encoded."""
    return not (info.vcodec == "h264" and info.pix_fmt in ("yuv420p", "yuvj420p") and info.height <= 1080
                and (not info.vprofile or info.vprofile in TV_H264_PROFILES))  # fmt: skip


def export_tv_mp4(src: str, info: MediaInfo, audio_m4a: Path, out: Path, audio_lang: str,
                  burn_srt: Path | None = None, progress=None, cancelled=lambda: False) -> None:  # fmt: skip
    """The most compatible file there is: one H.264 video track + one stereo AAC track in an MP4.

    burn_srt draws those subtitles into the picture (works on any TV, but re-encodes the video).
    ffmpeg runs inside the subtitle's folder so the filter gets a bare file name (no Windows path escaping).
    """
    audio = ["-map", "1:a:0", "-c:a", "copy", "-metadata:s:a:0", f"language={ISO639_2.get(audio_lang, audio_lang)}"]
    tail = [*audio, "-sn", "-dn", "-map_metadata", "-1", "-map_chapters", "-1", "-movflags", "+faststart", str(out)]
    cwd = None
    if info.vcodec is None:
        run(["-i", str(audio_m4a), "-map", "0:a:0", "-c:a", "copy", "-movflags", "+faststart", str(out)],
            info.duration, progress, cancelled)  # fmt: skip
        return
    if not burn_srt and not tv_needs_encode(info):
        run(["-i", src, "-i", str(audio_m4a), "-map", "0:v:0", "-c:v", "copy", *tail], info.duration, progress, cancelled)
        return
    vf = "scale=-2:'min(1080,ih)',format=yuv420p"
    if burn_srt:
        cwd = burn_srt.parent
        style = "FontName=Tahoma,FontSize=20,Bold=1,Outline=2,Shadow=1,MarginV=22,MarginL=36,MarginR=36,BorderStyle=1"
        vf += f",subtitles={burn_srt.name}:charenc=UTF-8:force_style='{style}'"
    src_abs, audio_abs = str(Path(src).resolve()), str(audio_m4a.resolve())
    common = ["-i", src_abs, "-i", audio_abs, "-map", "0:v:0", "-vf", vf]
    out_abs = str(out.resolve())
    tail[-1] = out_abs
    if has_nvenc():
        try:
            run(["-hwaccel", "auto", *common, "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "21",
                 "-profile:v", "high", "-level", "4.1", *tail], info.duration, progress, cancelled, cwd)  # fmt: skip
            return
        except RuntimeError:
            pass
    run([*common, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-profile:v", "high", "-level", "4.1",
         *tail], info.duration, progress, cancelled, cwd)  # fmt: skip


_RUBBERBAND: bool | None = None


def stretch(audio, sr: int, speed: float):
    """Change speaking speed without changing pitch (rubberband if this ffmpeg has it, else atempo)."""
    import numpy as np

    global _RUBBERBAND
    if abs(speed - 1.0) < 0.02 or not len(audio):
        return audio
    require()
    if _RUBBERBAND is None:
        out = subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True, creationflags=NO_WINDOW)
        _RUBBERBAND = " rubberband " in out.stdout
    filt = f"rubberband=tempo={speed:.4f}:pitchq=quality" if _RUBBERBAND else f"atempo={speed:.4f}"
    fmt = ["-f", "f32le", "-ar", str(sr), "-ac", "1"]
    p = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", *fmt, "-i", "pipe:0", "-af", filt, *fmt, "pipe:1"],
                       input=np.ascontiguousarray(audio, dtype=np.float32).tobytes(), capture_output=True,
                       creationflags=NO_WINDOW)  # fmt: skip
    if p.returncode != 0 or not p.stdout:
        raise RuntimeError(f"ffmpeg stretch failed: {p.stderr.decode('utf-8', 'replace')[-300:]}")
    return np.frombuffer(p.stdout, np.float32).copy()
