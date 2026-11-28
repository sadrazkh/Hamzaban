"""A local stand-in for the Gemini API, for developing and testing without a real key.

It answers generateContent the way the real API documents it: translations as JSON text, speech as a base64
WAV (24 kHz mono) in inlineData. Speech is made with the local Piper voices, and "<long pause>" becomes 0.9 s
of silence, like the real model pausing between lines. Translations are the source line prefixed with "«G» ".

    .venv\\Scripts\\python scripts\\gemini_mock.py --port 8799
    set HAMZABAN_GEMINI_BASE=http://127.0.0.1:8799/v1beta   (then use the API key "mock-key")

--every-429 N   answer every Nth request with HTTP 429 and a 1 s retryDelay (tests the retry logic)
GET /stats      how many requests of each kind were made
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hamzaban.engines.tts import TTS  # noqa: E402

KEY = "mock-key"
app = FastAPI()
tts = TTS()
stats = {"text": 0, "tts": 0, "errors": 0, "total": 0}
opts = {"every_429": 0}


def err(code: int, status: str, msg: str, details=None):
    stats["errors"] += 1
    return JSONResponse({"error": {"code": code, "message": msg, "status": status, "details": details or []}}, code)


@app.get("/stats")
def get_stats():
    return stats


@app.post("/v1beta/models/{target}")
async def generate(target: str, req: Request):
    stats["total"] += 1
    model, _, action = target.partition(":")
    if action != "generateContent":
        return err(404, "NOT_FOUND", f"unknown action {action}")
    if req.headers.get("x-goog-api-key") != KEY:
        return err(400, "INVALID_ARGUMENT", "API key not valid. Please pass a valid API key.",
                   [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "API_KEY_INVALID"}])
    if opts["every_429"] and stats["total"] % opts["every_429"] == 0:
        return err(429, "RESOURCE_EXHAUSTED", "Resource has been exhausted (e.g. check quota).",
                   [{"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "1s"}])
    body = await req.json()
    gc = body.get("generationConfig") or {}
    part = body["contents"][0]["parts"][0]
    if gc.get("responseModalities") == ["AUDIO"]:
        if not model.endswith("-tts"):
            return err(400, "INVALID_ARGUMENT", "This model does not support audio output.")
        voice = ((gc.get("speechConfig") or {}).get("voiceConfig") or {}).get("voice")
        if not voice:
            return err(400, "INVALID_ARGUMENT", "Invalid JSON payload received. Unknown name or missing voice.")
        stats["tts"] += 1
        return {"candidates": [{"content": {"role": "model", "parts": [
            {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(speak(part["text"])).decode()}}]}}]}
    stats["text"] += 1
    m = re.search(r"Lines to translate \(JSON\):\n(.*)$", part["text"], re.S)
    lines = json.loads(m.group(1)) if m else []
    out = [{"i": x["i"], "t": f"«G» {x['t']}"} for x in lines]
    return {"candidates": [{"content": {"role": "model", "parts": [{"text": json.dumps(out, ensure_ascii=False)}]}}]}


def speak(text: str) -> bytes:
    sr = 24000
    pieces = []
    for seg in text.split("<long pause>"):
        seg = re.sub(r"«G»", "", seg).strip()
        if not seg:
            continue
        lang = "fa" if re.search(r"[؀-ۿ]", seg) else "en"
        vid = tts.default_voice(lang)
        a, rate = tts.synth(seg, vid, 1.0)
        a = soxr.resample(a, rate, sr).astype(np.float32)
        if pieces:
            pieces.append(np.zeros(int(sr * 0.9), np.float32))
        pieces.append(np.concatenate([np.zeros(int(sr * 0.15), np.float32), a, np.zeros(int(sr * 0.2), np.float32)]))
    buf = io.BytesIO()
    sf.write(buf, np.concatenate(pieces) if pieces else np.zeros(sr // 2, np.float32), sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8799)
    ap.add_argument("--every-429", type=int, default=0)
    a = ap.parse_args()
    opts["every_429"] = a.every_429
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")
