"""Machine translation with HY-MT1.5-1.8B served by a llama.cpp sidecar (llama-server)."""
from __future__ import annotations

import logging
import re
import socket
import subprocess
import threading
import time

import httpx

from .. import config

log = logging.getLogger("mt")

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Translator:
    def __init__(self, use_gpu: bool = True, parallel: int = 4):
        self.use_gpu = use_gpu
        self.parallel = parallel
        self.proc: subprocess.Popen | None = None
        self.port = 0
        self.device = "?"
        self._lock = threading.Lock()
        self._client = httpx.Client(timeout=120)

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def available(self) -> bool:
        return config.MT_MODEL.exists() and config.LLAMA_SERVER.exists()

    def running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    # ---------- process management ----------
    def _pick_gpu(self) -> str | None:
        """Prefer the discrete GPU on laptops that also expose an iGPU to Vulkan."""
        try:
            out = subprocess.run(
                [str(config.LLAMA_SERVER), "--list-devices"],
                capture_output=True,
                text=True,
                timeout=60,
                creationflags=NO_WINDOW,
            )
            devs = re.findall(r"^\s*(\w+\d+):\s*(.+?)\s*\((\d+) MiB", out.stdout + out.stderr, re.M)
            if not devs:
                return None
            pref = [d for d in devs if re.search(r"nvidia|radeon rx|geforce|rtx|arc a", d[1], re.I)]
            best = max(pref or devs, key=lambda d: int(d[2]))
            log.info("llama.cpp devices: %s -> %s", devs, best[0])
            return best[0]
        except Exception as e:
            log.warning("could not list llama.cpp devices: %s", e)
            return None

    def start(self) -> None:
        with self._lock:
            if self.running():
                return
            if not self.available():
                raise RuntimeError("translation model or llama-server is missing; run scripts/download_models.py")
            attempts = []
            if self.use_gpu:
                dev = self._pick_gpu()
                attempts.append(["-ngl", "99"] + (["--device", dev] if dev else []))
            attempts.append(["-ngl", "0", "--device", "none"])
            last_err = ""
            for extra in attempts:
                self.port = _free_port()
                cmd = [
                    str(config.LLAMA_SERVER),
                    "-m", str(config.MT_MODEL),
                    "--host", "127.0.0.1",
                    "--port", str(self.port),
                    "-c", str(2048 * self.parallel),
                    "-np", str(self.parallel),
                    *extra,
                ]  # fmt: skip
                logf = open(config.LOGS / "llama-server.log", "w", encoding="utf-8", errors="replace")
                self.proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
                if self._wait_ready(90):
                    self.device = "gpu" if extra[1] != "0" else "cpu"
                    log.info("llama-server ready on %s (%s)", self.port, self.device)
                    return
                last_err = (config.LOGS / "llama-server.log").read_text("utf-8", "replace")[-800:]
                self._kill()
            raise RuntimeError("llama-server failed to start:\n" + last_err)

    def warm(self) -> None:
        """Start the server and push a few parallel requests through it: the very first batch on a fresh
        Vulkan device compiles its pipelines and can stall for ~15 s, better paid while ASR is running."""
        from concurrent.futures import ThreadPoolExecutor

        try:
            self.start()
            with ThreadPoolExecutor(self.parallel) as ex:
                list(ex.map(lambda s: self._complete(self.build_prompt(s, "en", "fa"), s),
                            ["Hello.", "How are you today?", "Thank you very much.", "See you tomorrow."][: self.parallel]))  # fmt: skip
        except Exception as e:  # warming is best effort
            log.warning("warm-up failed: %s", e)

    def _wait_ready(self, timeout: float) -> bool:
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.proc and self.proc.poll() is not None:
                return False
            try:
                r = self._client.get(self.base + "/health", timeout=2)
                if r.status_code == 200:
                    return True
            except httpx.HTTPError:
                pass
            time.sleep(0.4)
        return False

    def _kill(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

    def stop(self) -> None:
        with self._lock:
            self._kill()

    # ---------- translation ----------
    @staticmethod
    def build_prompt(text: str, src: str | None, tgt: str, context: list[str] | None = None) -> str:
        en_name = config.LANGS.get(tgt, ("", tgt, tgt))[1]
        zh_name = config.LANGS.get(tgt, ("", tgt, tgt))[2]
        if context:
            ctx = "\n".join(c for c in context if c.strip())
            return f"{ctx}\n参考上面的信息，把下面的文本翻译成{zh_name}，注意不需要翻译上文，也不要额外解释：\n{text}"
        if src == "zh" or tgt == "zh":
            return f"将以下文本翻译为{zh_name}，注意只需要输出翻译后的结果，不要额外解释：\n\n{text}"
        return f"Translate the following segment into {en_name}, without additional explanation.\n\n{text}"

    def translate(self, text: str, src: str | None, tgt: str, context: list[str] | None = None) -> str:
        text = text.strip()
        if not text:
            return ""
        if src and src == tgt:
            return text
        if not self.running():
            self.start()
        out = self._complete(self.build_prompt(text, src, tgt, context), text)
        # Small models sometimes translate the context instead of the line: a short line that comes back
        # much longer than itself is retried without context.
        if context and len(out) > 2.2 * len(text) + 25:
            log.info("context leak suspected, retrying without context: %r -> %r", text, out)
            out = self._complete(self.build_prompt(text, src, tgt, None), text)
        return out

    def _complete(self, prompt: str, text: str) -> str:
        body = {
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
            "top_k": 20,
            "top_p": 0.6,
            "repeat_penalty": 1.05,
            "max_tokens": min(64 + len(text) * 3, 1024),
            "stream": False,
        }
        for attempt in range(2):
            try:
                r = self._client.post(self.base + "/v1/chat/completions", json=body)
                r.raise_for_status()
                out = r.json()["choices"][0]["message"]["content"]
                return _clean(out, text)
            except (httpx.HTTPError, KeyError) as e:
                log.warning("translate failed (%s), attempt %d", e, attempt)
                if not self.running():
                    self.start()
        return ""


def looks_like_echo(tgt: str, src: str, prev_tgts: list[str], prev_srcs: list[str]) -> bool:
    """True when a line's translation is (nearly) a copy of a neighbour's although the sources differ:
    the model translated the context instead of the line."""
    from difflib import SequenceMatcher

    if not tgt:
        return False
    for pt, ps in zip(prev_tgts, prev_srcs):
        if pt and SequenceMatcher(None, tgt, pt).ratio() > 0.72 and SequenceMatcher(None, src, ps).ratio() < 0.6:
            return True
    return False


def _clean(s: str, source: str = "") -> str:
    s = re.sub(r"</?target>|</?source>", "", s).strip()
    # With context prompts the model sometimes appends a translation of the context too: a one-line
    # source gets a one-line answer.
    if "\n" not in source.strip():
        s = next((ln.strip() for ln in s.splitlines() if ln.strip()), "")
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'«»“”":
        s = s[1:-1].strip()
    return s
