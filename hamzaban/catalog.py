"""Every downloadable model, with where it comes from, how big it is and how to tell it is installed."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import config

LLAMA_BUILD = "b12816"
SHERPA = "https://github.com/k2-fsa/sherpa-onnx/releases/download"


@dataclass
class Item:
    key: str
    title: str
    desc: str
    size_mb: int
    group: str  # asr | mt | tts | core
    required: bool
    spec: dict = field(repr=False)
    lang: str = ""
    title_en: str = ""
    desc_en: str = ""

    @property
    def base(self) -> Path:
        return config.ROOT / self.spec.get("base", "models")

    @property
    def target(self) -> Path:
        """File or folder whose presence means "installed" (also what gets deleted)."""
        s = self.spec
        dest = self.base / s["dest"]
        if "tar" in s:
            return dest / s["tar"].rsplit("/", 1)[1].removesuffix(".tar.bz2")
        if "zip" in s:
            return dest
        return dest

    def installed(self) -> bool:
        s = self.spec
        t = self.target
        if "hf" in s:
            return (t / ".complete").exists()  # written by downloader.install after sizes were verified
        if "zip" in s:
            return (t / "llama-server.exe").exists()
        return t.exists()

    def to_dict(self) -> dict:
        return {"key": self.key, "title": self.title, "desc": self.desc, "title_en": self.title_en or self.title,
                "desc_en": self.desc_en or self.desc, "size_mb": self.size_mb, "group": self.group,
                "required": self.required, "lang": self.lang, "installed": self.installed()}  # fmt: skip


def _voice(key: str, file: str, title: str, desc: str, lang: str, title_en: str, desc_en: str, required=False) -> Item:
    return Item(key, title, desc, 67, "tts", required, {"tar": f"{SHERPA}/tts-models/{file}.tar.bz2", "dest": "tts"},
                lang, title_en, desc_en)


CATALOG: list[Item] = [
    Item("whisper-turbo", "Whisper large-v3-turbo", "گفتار به متن برای ۹۹ زبان", 1620, "asr", True,
         {"hf": "mobiuslabsgmbh/faster-whisper-large-v3-turbo", "dest": "asr/whisper-turbo"},
         "", "", "Speech to text for 99 languages"),
    Item("nava", "Nava", "گفتار به متن مخصوص فارسی؛ فارسیِ محاوره را خیلی بهتر می‌فهمد", 1620, "asr", False,
         {"hf": "Nimruz/Nava-ct2", "dest": "asr/nava-fa"}, "fa",
         "Nava", "Persian speech to text; much better with conversational Persian"),
    Item("hymt", "HY-MT 1.5 · 1.8B", "ترجمه‌ی ۳۳ زبان، از جمله فارسی", 1135, "mt", True,
         {"hf": "tencent/HY-MT1.5-1.8B-GGUF", "files": ["HY-MT1.5-1.8B-Q4_K_M.gguf", "License.txt"],
          "dest": "mt/hy-mt1.5-1.8b"}, "", "", "Translation between 33 languages, Persian included"),
    Item("llama", "llama.cpp", "موتور اجرای مدل ترجمه روی کارت گرافیک (Vulkan)", 39, "core", True,
         {"zip": f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_BUILD}/llama-{LLAMA_BUILD}-bin-win-vulkan-x64.zip",
          "dest": "llama", "base": "bin"}, "", "", "Runs the translation model on the GPU (Vulkan)"),
    Item("vad", "Silero VAD", "تشخیص شروع و پایان جمله در ترجمه‌ی زنده", 2, "core", True,
         {"url": f"{SHERPA}/asr-models/silero_vad_v5.onnx", "dest": "vad/silero_vad.onnx"},
         "", "", "Finds where sentences start and end in live mode"),
    Item("uvr", "UVR MDX-Net", "جدا کردن دیالوگ از موسیقی و افکت فیلم", 67, "core", False,
         {"url": f"{SHERPA}/source-separation-models/UVR-MDX-NET-Inst_HQ_3.onnx",
          "dest": "separation/UVR-MDX-NET-Inst_HQ_3.onnx"}, "", "", "Separates dialogue from the film's music and effects"),
    _voice("tts-fa-amir", "vits-piper-fa_IR-amir-medium", "امیر", "صدای مرد فارسی", "fa", "Amir", "Persian, male", True),
    _voice("tts-fa-gyro", "vits-piper-fa_IR-gyro-medium", "جایرو", "صدای مرد فارسی", "fa", "Gyro", "Persian, male"),
    _voice("tts-fa-ganji", "vits-piper-fa_IR-ganji-medium", "گنجی", "صدای مرد فارسی", "fa", "Ganji", "Persian, male"),
    _voice("tts-fa-haaniye", "vits-piper-fa-haaniye_low", "هانیه", "صدای زن فارسی", "fa", "Haaniye", "Persian, female"),
    _voice("tts-en-lessac", "vits-piper-en_US-lessac-medium", "Lessac", "صدای زن انگلیسی", "en", "Lessac", "English, female", True),
    _voice("tts-en-amy", "vits-piper-en_US-amy-medium", "Amy", "صدای زن انگلیسی", "en", "Amy", "English, female"),
]  # fmt: skip

BY_KEY = {i.key: i for i in CATALOG}


def missing_required() -> list[Item]:
    return [i for i in CATALOG if i.required and not i.installed()]
