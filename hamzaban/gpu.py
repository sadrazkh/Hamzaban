"""Make the installed CUDA / cuDNN DLLs visible to CTranslate2 (faster-whisper) on Windows."""
from __future__ import annotations

import glob
import os
import sys

_done = False


def setup_dll_paths() -> list[str]:
    global _done
    if _done or sys.platform != "win32":
        return []
    _done = True
    cands: list[str] = []
    for k, v in os.environ.items():
        if k == "CUDA_PATH" or k.startswith("CUDA_PATH_V12"):
            cands.append(os.path.join(v, "bin"))
    # cuDNN 9 installs per-CUDA-version bin folders: ...\CUDNN\v9.x\bin\12.x
    cands += sorted(glob.glob(r"C:\Program Files\NVIDIA\CUDNN\v9*\bin\12*"), reverse=True)
    # pip-installed nvidia-* wheels, if someone prefers those
    for sp in sys.path:
        cands += glob.glob(os.path.join(sp, "nvidia", "*", "bin"))
    found = []
    for d in dict.fromkeys(cands):
        if os.path.isdir(d):
            try:
                os.add_dll_directory(d)
            except OSError:
                continue
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
            found.append(d)
    return found


def cuda_device_count() -> int:
    setup_dll_paths()
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count()
    except Exception:
        return 0


def gpu_name() -> str | None:
    import subprocess

    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return out.stdout.strip().splitlines()[0] if out.returncode == 0 and out.stdout.strip() else None
    except Exception:
        return None
