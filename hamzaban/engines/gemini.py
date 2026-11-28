"""Optional online engine: Google Gemini for translation and speech, with the user's own API key.

Only text is sent: subtitle lines to translate, and translated lines to speak. Video and audio stay local.
Everything Gemini speaks is cached on disk, so a re-dub (another pace, another background mix) costs nothing.

To save requests on the free tier, consecutive lines are spoken in one request with long pauses between them
and the audio is cut at those pauses; when the cut does not look right, those lines are requested one by one.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import re
import time
from typing import Callable

import numpy as np
import soundfile as sf

from .. import config

log = logging.getLogger("gemini")

API = os.environ.get("HAMZABAN_GEMINI_BASE", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")
KEY_URL = "https://aistudio.google.com/apikey"
TEXT_MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
TTS_MODELS = ["gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts"]
DEFAULTS = {"api_key": "", "text_model": TEXT_MODELS[0], "tts_model": TTS_MODELS[0],
            "style": "Read like a calm, clear documentary narrator, with natural intonation."}  # fmt: skip
GENTLE_STYLE = " Speak at a slow, relaxed pace."
CACHE = config.DATA / "cache" / "gemini"

# name, descriptor (English, Persian), gender
VOICES = [
    ("Charon", "Informative", "آموزشی", "m"), ("Rasalgethi", "Informative", "آموزشی", "m"),
    ("Sadaltager", "Knowledgeable", "دانا", "m"), ("Iapetus", "Clear", "شفاف", "m"),
    ("Schedar", "Even", "آرام و یکنواخت", "m"), ("Alnilam", "Firm", "محکم", "m"), ("Orus", "Firm", "محکم", "m"),
    ("Algieba", "Smooth", "نرم", "m"), ("Algenib", "Gravelly", "زبر", "m"), ("Enceladus", "Breathy", "نفس‌دار", "m"),
    ("Umbriel", "Easy-going", "آسوده", "m"), ("Achird", "Friendly", "دوستانه", "m"),
    ("Zubenelgenubi", "Casual", "خودمانی", "m"), ("Puck", "Upbeat", "سرزنده", "m"), ("Fenrir", "Excitable", "پرهیجان", "m"),
    ("Sadachbia", "Lively", "پرانرژی", "m"),
    ("Kore", "Firm", "محکم", "f"), ("Sulafat", "Warm", "گرم", "f"), ("Vindemiatrix", "Gentle", "ملایم", "f"),
    ("Achernar", "Soft", "لطیف", "f"), ("Gacrux", "Mature", "پخته", "f"), ("Erinome", "Clear", "شفاف", "f"),
    ("Despina", "Smooth", "نرم", "f"), ("Aoede", "Breezy", "سبک", "f"), ("Callirrhoe", "Easy-going", "آسوده", "f"),
    ("Autonoe", "Bright", "روشن", "f"), ("Zephyr", "Bright", "روشن", "f"), ("Leda", "Youthful", "جوان", "f"),
    ("Laomedeia", "Upbeat", "سرزنده", "f"), ("Pulcherrima", "Forward", "رک", "f"),
]  # fmt: skip
VOICE_NAMES = {v[0] for v in VOICES}
SAMPLES = {"fa": "سلام! این نمونه‌ی صدای من برای دوبله‌ی همزبان است.", "en": "Hello! This is how I sound in a Hamzaban dub."}

PAUSE = "\n<long pause>\n"
CHUNK_LINES, CHUNK_CHARS = 8, 700
TRANSLATE_BATCH, TRANSLATE_CONTEXT = 40, 4


class GeminiError(RuntimeError):
    """str(ex) is an error code the UI translates: gemini_no_key, gemini_auth, gemini_limit, gemini_failed."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code, self.detail = code, detail


def lang_name(code: str) -> str:
    return config.LANGS.get(code, (code, code, code))[1]


class Gemini:
    def __init__(self, get_settings: Callable[[], dict]):
        self._get = get_settings
        self._client = None
        self._tts_form = "voice"  # documented form; "prebuilt" is the older speechConfig shape
        self.requests = 0
        self.last_error: GeminiError | None = None

    # ------------------------------------------------------------------ settings
    def cfg(self) -> dict:
        return {**DEFAULTS, **(self._get() or {})}

    @property
    def key(self) -> str:
        return (self.cfg().get("api_key") or os.environ.get("GEMINI_API_KEY") or "").strip()

    def configured(self) -> bool:
        return bool(self.key)

    def style(self, pace: str = "normal") -> str:
        s = (self.cfg().get("style") or DEFAULTS["style"]).strip()
        return s + (GENTLE_STYLE if pace == "gentle" else "")

    # ------------------------------------------------------------------ http
    def _http(self):
        if self._client is None:
            import httpx

            self._client = httpx.Client(timeout=httpx.Timeout(120.0, connect=15.0))
        return self._client

    def _post(self, model: str, body: dict, cancelled: Callable[[], bool] = lambda: False) -> dict:
        if not self.key:
            raise GeminiError("gemini_no_key")
        url = f"{API}/models/{model}:generateContent"
        delay = 2.0
        for attempt in range(8):
            if cancelled():
                raise InterruptedError
            try:
                r = self._http().post(url, json=body, headers={"x-goog-api-key": self.key})
            except Exception as ex:  # network trouble: retry a few times
                if attempt >= 3:
                    raise GeminiError("gemini_failed", f"network: {ex}") from ex
                self._sleep(delay, cancelled)
                delay *= 2
                continue
            self.requests += 1
            if r.status_code == 200:
                return r.json()
            err = _error(r)
            msg = err.get("message", "")
            if r.status_code in (401, 403) or "API_KEY" in json.dumps(err) or "API key" in msg:
                raise GeminiError("gemini_auth", msg)
            if r.status_code == 429:
                wait = _retry_delay(err)
                if re.search(r"per day|PerDay|daily", json.dumps(err), re.I) or wait > 120 or attempt >= 6:
                    raise GeminiError("gemini_limit", msg)
                log.info("gemini rate limited; waiting %.0fs", wait or delay)
                self._sleep(wait or delay, cancelled)
                delay = min(delay * 2, 60)
                continue
            if r.status_code >= 500 and attempt < 4:
                self._sleep(delay, cancelled)
                delay *= 2
                continue
            raise GeminiError("gemini_failed", f"HTTP {r.status_code}: {msg[:300]}")
        raise GeminiError("gemini_limit")

    @staticmethod
    def _sleep(sec: float, cancelled) -> None:
        end = time.time() + sec
        while time.time() < end:
            if cancelled():
                raise InterruptedError
            time.sleep(0.2)

    # ------------------------------------------------------------------ translation
    def translate_batch(self, lines: list[str], src: str, tgt: str, context: list[str] | None = None,
                        cancelled=lambda: False) -> list[str | None]:  # fmt: skip
        """Translate a batch of subtitle lines; returns one entry per line (None where the reply missed it)."""
        sys_text = (
            f"You are a professional subtitle translator and dubbing script writer. Translate each line from "
            f"{lang_name(src)} into natural, fluent spoken {lang_name(tgt)} that a dubbing actor can read aloud. "
            "Keep the meaning, tone and register; keep names and terms consistent; keep each translation about as "
            "long as the original so the dub fits its time. Never merge, split, skip or add lines. "
            'Reply with a JSON array holding one object per input line: {"i": its number, "t": the translation}.'
        )
        if tgt == "fa":
            sys_text += " Write standard Iranian Persian as used in TV documentaries and dubbing, with Persian punctuation."
        user = ""
        if context:
            user += "Earlier lines, for context only (do not translate them):\n" + "\n".join(context) + "\n\n"
        user += "Lines to translate (JSON):\n" + json.dumps([{"i": k, "t": s} for k, s in enumerate(lines)], ensure_ascii=False)
        body = {
            "systemInstruction": {"parts": [{"text": sys_text}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
                "responseSchema": {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["i", "t"],
                                   "properties": {"i": {"type": "INTEGER"}, "t": {"type": "STRING"}}}},
            },
        }  # fmt: skip
        data = self._post(self.cfg()["text_model"], body, cancelled)
        text = "".join(p.get("text", "") for p in _parts(data) if not p.get("thought"))
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
        out: list[str | None] = [None] * len(lines)
        try:
            items = json.loads(text)
        except ValueError:
            log.warning("gemini translation was not JSON: %r", text[:200])
            return out
        for it in items if isinstance(items, list) else []:
            try:
                i, t = int(it["i"]), str(it["t"]).strip()
            except (KeyError, TypeError, ValueError):
                continue
            if 0 <= i < len(lines) and t:
                out[i] = t
        return out

    def translate_all(self, texts: list[str], src: str, tgt: str, prog=lambda p: None, cancelled=lambda: False) -> list[str | None]:
        """Translate in batches. If Gemini stops part-way (a limit, an outage), the lines done so far are kept,
        the rest come back as None, and the error is in self.last_error."""
        out: list[str | None] = []
        self.last_error = None
        for k in range(0, len(texts), TRANSLATE_BATCH):
            batch = texts[k : k + TRANSLATE_BATCH]
            ctx = texts[max(0, k - TRANSLATE_CONTEXT) : k]
            try:
                out += self.translate_batch(batch, src, tgt, ctx, cancelled)
            except GeminiError as ex:
                if not any(out):
                    raise
                self.last_error = ex
                return out + [None] * (len(texts) - len(out))
            prog(min(1.0, (k + len(batch)) / max(len(texts), 1)))
        return out

    # ------------------------------------------------------------------ speech
    def tts(self, text: str, voice: str, style: str = "", cancelled=lambda: False) -> tuple[np.ndarray, int]:
        """One request: the text spoken by a prebuilt voice. Returns mono float32 audio and its sample rate."""
        if voice not in VOICE_NAMES:
            raise GeminiError("gemini_failed", f"unknown voice {voice}")
        model = self.cfg()["tts_model"]
        for form in ([self._tts_form] + [f for f in ("voice", "prebuilt") if f != self._tts_form]):
            part: dict = {"text": text}
            if style and form == "voice":
                part["speech_metadata"] = {"style": style}
            elif style:
                part["text"] = f"{style}\n\n{text}"
            vc = {"voice": voice} if form == "voice" else {"prebuiltVoiceConfig": {"voiceName": voice}}
            body = {"contents": [{"role": "user", "parts": [part]}],
                    "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": vc}}}  # fmt: skip
            try:
                data = self._post(model, body, cancelled)
            except GeminiError as ex:  # an API that only knows the other request shape answers 400
                if ex.code == "gemini_failed" and "HTTP 400" in ex.detail and form == self._tts_form:
                    log.info("gemini tts: %s form rejected, trying the other one", form)
                    continue
                raise
            self._tts_form = form
            return _audio(data)
        raise GeminiError("gemini_failed", "speech request rejected")

    def cached(self, text: str, voice: str, style: str) -> tuple[np.ndarray, int] | None:
        p = self._cache_path(text, voice, style)
        if p.exists():
            a, sr = sf.read(str(p), dtype="float32")
            return a, sr
        return None

    def _cache_path(self, text: str, voice: str, style: str):
        h = hashlib.sha1("\x1f".join((self.cfg()["tts_model"], voice, style, text)).encode("utf-8")).hexdigest()
        return CACHE / f"{h}.wav"

    def _store(self, text: str, voice: str, style: str, audio: np.ndarray, sr: int) -> None:
        CACHE.mkdir(parents=True, exist_ok=True)
        p = self._cache_path(text, voice, style)
        tmp = p.with_suffix(".tmp.wav")
        sf.write(str(tmp), audio, sr, subtype="PCM_16")
        tmp.replace(p)

    def lines_audio(self, texts: list[str], voice: str, style: str, prog=lambda p: None,
                    cancelled=lambda: False) -> dict[str, tuple[np.ndarray, int]]:  # fmt: skip
        """Speak every distinct line (cached ones are free). Lines go in groups, cut apart at the pauses."""
        out: dict[str, tuple[np.ndarray, int]] = {}
        todo: list[str] = []
        for t in dict.fromkeys(x.strip() for x in texts if x and x.strip()):
            hit = self.cached(t, voice, style)
            if hit is not None:
                out[t] = hit
            else:
                todo.append(t)
        total, done = len(todo), 0
        for chunk in _chunks(todo):
            if cancelled():
                raise InterruptedError
            pieces = None
            if len(chunk) > 1:
                audio, sr = self.tts(PAUSE.join(chunk), voice, style, cancelled)
                pieces = split_by_pauses(audio, sr, chunk)
                if pieces is None:
                    log.info("gemini: could not cut a %d-line group cleanly; asking line by line", len(chunk))
            if pieces is None:
                pieces = []
                for line in chunk:
                    a, sr = self.tts(line, voice, style, cancelled)
                    pieces.append(a)
                    self._store(line, voice, style, a, sr)
                    out[line] = (a, sr)
                    done += 1
                    prog(done / max(total, 1))
                continue
            for line, a in zip(chunk, pieces):
                self._store(line, voice, style, a, sr)
                out[line] = (a, sr)
            done += len(chunk)
            prog(done / max(total, 1))
        prog(1.0)
        return out

    def sample(self, voice: str, lang: str) -> bytes:
        """A short sample sentence as WAV bytes (cached), for the voice preview button."""
        text = SAMPLES.get(lang, SAMPLES["en"])
        style = self.style()
        hit = self.cached(text, voice, style)
        if hit is None:
            a, sr = self.tts(text, voice, style)
            self._store(text, voice, style, a, sr)
        else:
            a, sr = hit
        buf = io.BytesIO()
        sf.write(buf, a, sr, format="WAV", subtype="PCM_16")
        return buf.getvalue()


# ---------------------------------------------------------------------- helpers
def _parts(data: dict) -> list[dict]:
    cands = data.get("candidates") or []
    if not cands:
        fb = data.get("promptFeedback", {})
        raise GeminiError("gemini_failed", f"no answer ({fb.get('blockReason', 'empty')})")
    return (cands[0].get("content") or {}).get("parts") or []


def _audio(data: dict) -> tuple[np.ndarray, int]:
    for p in _parts(data):
        blob = p.get("inlineData") or p.get("inline_data")
        if not blob or not blob.get("data"):
            continue
        raw = base64.b64decode(blob["data"])
        mime = (blob.get("mimeType") or blob.get("mime_type") or "").lower()
        if raw[:4] == b"RIFF" or "wav" in mime:
            a, sr = sf.read(io.BytesIO(raw), dtype="float32")
            if a.ndim > 1:
                a = a.mean(axis=1)
            return a.astype(np.float32), int(sr)
        m = re.search(r"rate=(\d+)", mime)
        return np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0, int(m.group(1)) if m else 24000
    raise GeminiError("gemini_failed", "the answer had no audio")


def _error(r) -> dict:
    try:
        return r.json().get("error") or {}
    except ValueError:
        return {"message": r.text[:300]}


def _retry_delay(err: dict) -> float:
    for d in err.get("details") or []:
        v = d.get("retryDelay") if isinstance(d, dict) else None
        if v:
            m = re.match(r"([\d.]+)s", str(v))
            if m:
                return float(m.group(1))
    return 0.0


def _chunks(lines: list[str]):
    cur: list[str] = []
    n = 0
    for s in lines:
        if cur and (len(cur) >= CHUNK_LINES or n + len(s) > CHUNK_CHARS):
            yield cur
            cur, n = [], 0
        cur.append(s)
        n += len(s)
    if cur:
        yield cur


def split_by_pauses(audio: np.ndarray, sr: int, lines: list[str], min_gap: float = 0.22) -> list[np.ndarray] | None:
    """Cut audio of N lines (spoken with long pauses between them) into N pieces, or None if it does not fit.

    Takes the N-1 longest silences as the cuts, then checks that every piece is roughly as long as its share of
    the text predicts, so a missed or merged line is caught instead of shifting every later line.
    """
    n = len(lines)
    if n == 1:
        return [audio]
    hop = max(1, int(sr * 0.02))
    frames = len(audio) // hop
    if frames < n * 5:
        return None
    rms = np.sqrt(np.mean(audio[: frames * hop].reshape(frames, hop) ** 2, axis=1))
    loud = rms > max(1e-3, 0.06 * float(np.percentile(rms, 90)))
    idx = np.flatnonzero(loud)
    if len(idx) == 0:
        return None
    first, last = idx[0], idx[-1]
    gaps = []  # (length in frames, start, end) of silent runs inside the speech
    k = first
    while k <= last:
        if not loud[k]:
            s = k
            while k <= last and not loud[k]:
                k += 1
            gaps.append((k - s, s, k))
        else:
            k += 1
    if len(gaps) < n - 1:
        return None
    best = sorted(gaps, reverse=True)[: n - 1]
    if best[-1][0] * hop / sr < min_gap:
        return None
    cuts = sorted((s + e) // 2 for _, s, e in best)
    bounds = [first] + cuts + [last + 1]
    pieces = [audio[bounds[i] * hop : bounds[i + 1] * hop] for i in range(n)]
    # sanity check: speech length of each piece vs. its share of the characters
    speech = [max(1, int(loud[bounds[i] : bounds[i + 1]].sum())) for i in range(n)]
    chars = [max(4, len(re.sub(r"\s+", "", s))) for s in lines]
    ts, tc = sum(speech), sum(chars)
    for sp, ch in zip(speech, chars):
        ratio = (sp / ts) / (ch / tc)
        if not 0.4 <= ratio <= 2.5:
            return None
    return pieces
