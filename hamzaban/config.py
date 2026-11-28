"""Paths, languages and persisted settings."""
from __future__ import annotations

import json
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
BIN = ROOT / "bin"
DATA = ROOT / "data"
JOBS = DATA / "jobs"
WEB = ROOT / "web"
LOGS = DATA / "logs"

for _d in (DATA, JOBS, LOGS):
    _d.mkdir(parents=True, exist_ok=True)

ASR_MODELS = {
    "turbo": MODELS / "asr" / "whisper-turbo",  # multilingual (used for every language but Persian)
    "nava": MODELS / "asr" / "nava-fa",  # Persian fine-tune of whisper-large-v3-turbo
}
MT_MODEL = MODELS / "mt" / "hy-mt1.5-1.8b" / "HY-MT1.5-1.8B-Q4_K_M.gguf"
LLAMA_SERVER = BIN / "llama" / "llama-server.exe"
VAD_MODEL = MODELS / "vad" / "silero_vad.onnx"
UVR_MODEL = MODELS / "separation" / "UVR-MDX-NET-Inst_HQ_3.onnx"
TTS_DIR = MODELS / "tts"

# code -> (Persian name, English name, Chinese name used by HY-MT prompts)
LANGS: dict[str, tuple[str, str, str]] = {
    "en": ("انگلیسی", "English", "英语"),
    "fa": ("فارسی", "Persian", "波斯语"),
    "ar": ("عربی", "Arabic", "阿拉伯语"),
    "tr": ("ترکی", "Turkish", "土耳其语"),
    "fr": ("فرانسوی", "French", "法语"),
    "de": ("آلمانی", "German", "德语"),
    "es": ("اسپانیایی", "Spanish", "西班牙语"),
    "it": ("ایتالیایی", "Italian", "意大利语"),
    "pt": ("پرتغالی", "Portuguese", "葡萄牙语"),
    "ru": ("روسی", "Russian", "俄语"),
    "uk": ("اوکراینی", "Ukrainian", "乌克兰语"),
    "ja": ("ژاپنی", "Japanese", "日语"),
    "ko": ("کره‌ای", "Korean", "韩语"),
    "zh": ("چینی", "Chinese", "中文"),
    "hi": ("هندی", "Hindi", "印地语"),
    "ur": ("اردو", "Urdu", "乌尔都语"),
    "nl": ("هلندی", "Dutch", "荷兰语"),
    "pl": ("لهستانی", "Polish", "波兰语"),
    "he": ("عبری", "Hebrew", "希伯来语"),
}
RTL_LANGS = {"fa", "ar", "ur", "he"}

# Give the translator the previous lines as context? Better pronouns, but the 1.8B model sometimes
# translates the context instead of the line, which is far worse. Off by default.
TRANSLATE_WITH_CONTEXT = False

DEFAULT_SETTINGS = {
    "movie": {"src_lang": "auto", "tgt_lang": "fa", "voice": "", "dub": True, "bg_mode": "auto", "pace": "normal", "mt": "local"},
    # optional online engine; the key stays in data/settings.json on this computer and is never sent to the UI
    "gemini": {"api_key": "", "text_model": "gemini-3.5-flash-lite", "tts_model": "gemini-3.8-flash-lite-tts",
               "style": "Read like a calm, clear documentary narrator, with natural intonation."},
    "live": {
        "source": "mic",
        "input": None,
        "output": None,
        "src_lang": "fa",
        "tgt_lang": "en",
        "voice": "",
        "dub": True,
        "half_duplex": True,
    },
    "gpu": True,
}

_SETTINGS_FILE = DATA / "settings.json"
_lock = threading.Lock()


def load_settings() -> dict:
    s = json.loads(json.dumps(DEFAULT_SETTINGS))
    try:
        saved = json.loads(_SETTINGS_FILE.read_text("utf-8"))
        for k, v in saved.items():
            if isinstance(v, dict) and isinstance(s.get(k), dict):
                s[k].update(v)
            else:
                s[k] = v
    except (OSError, ValueError):
        pass
    return s


def save_settings(s: dict) -> None:
    with _lock:
        _SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=2), "utf-8")
