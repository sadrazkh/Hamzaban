<div align="center">

<img src="docs/assets/logo.svg" width="88" alt="Hamzaban logo" />

# Hamzaban · همزبان

**Offline speech translator and movie dubber.**<br/>
Subtitles and dubs your movies, and translates speech live: Whisper · HY‑MT · Piper, 100% on your own computer.

**English** · [فارسی](README.fa.md)

[![Live demo](https://img.shields.io/badge/▶_Live_demo_&_docs-sadrazkh.github.io%2FHamzaban-5fb4f5?style=for-the-badge)](https://sadrazkh.github.io/Hamzaban/)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white)
![Offline](https://img.shields.io/badge/100%25-offline-2fd5c6)
![Bilingual](https://img.shields.io/badge/UI-English%20%7C%20فارسی-8b7bff)
![GPU](https://img.shields.io/badge/GPU-optional%20(CUDA%20%2F%20Vulkan)-76B900?logo=nvidia&logoColor=white)
![Status](https://img.shields.io/badge/status-prototype-orange)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

<img src="docs/screenshots/en/player.png" alt="Hamzaban player: a Persian clip dubbed into English with bilingual subtitles" width="100%" />

</div>

---

## What it does

| | |
|---|---|
| 🎬 **Cinema** | Give it a movie. It transcribes the speech, translates it, and builds **subtitles** and a **dub** that you can switch on and off in its own player. Export everything as an MKV. |
| 🎙️ **Live translation** | From the microphone, system audio (YouTube, a call, a meeting) or a file, it translates and speaks **sentence by sentence**. While the speaker says the next sentence, the previous one is already being dubbed. |
| 🌐 **Bilingual** | The whole interface is in **English and Persian** (LTR and RTL), and it translates in both directions. 33 languages for translation, 99 for speech recognition. |
| 🔒 **Offline** | After a one-time model download, nothing ever leaves your computer. No account, no subscription. |

> [!TIP]
> **See it working:** the [project page](https://sadrazkh.github.io/Hamzaban/) has two real, unedited outputs (**English → Persian** and **Persian → English**) that you can play, switch between original and dub, and toggle subtitles. It also has an interactive simulator of the live pipeline.

## Real numbers

Measured on an ordinary laptop (Core i7‑11800H, RTX 3050 Ti with 4 GB):

| | |
|---|---|
| Live mode: end of a sentence → **dub starts playing** | **0.5–1.3 s** |
| Translating one sentence (HY‑MT on the GPU) | 0.2–0.4 s (~120 tokens/s) |
| 44 s English clip → Persian subtitles + dub | **15 s** |
| 32 s Persian clip → English subtitles + dub | **13 s** |

## How it works

```mermaid
flowchart LR
    A["🎧 Audio<br/>mic · system · movie"] --> B["✂️ Silero VAD<br/>sentence detection"]
    B --> C["📝 Whisper‑turbo / Nava<br/>speech → text"]
    C --> D["🌐 HY‑MT 1.5 · 1.8B<br/>translation"]
    D --> E["🗣️ Piper<br/>text → speech"]
    E --> F["🔊 live playback"]
    E --> G["🎚️ mixed over the film's music"]
    D --> H["💬 SRT subtitles"]
```

<details>
<summary><b>Why does the live dub feel almost simultaneous?</b></summary>
<br/>

Every stage runs in parallel, so sentence 2 is being heard while sentence 1 is translated and spoken:

```mermaid
gantt
    dateFormat ss
    axisFormat %S
    section Speaker
    Sentence 1 :s1, 00, 4s
    Sentence 2 :s2, after s1, 5s
    Sentence 3 :s3, after s2, 4s
    section Dub
    Dub 1 :d1, 05, 4s
    Dub 2 :d2, 10, 5s
    Dub 3 :d3, 14, 4s
```

When the dub falls behind (for example, translations that run longer than the original), playback speeds up gradually, up to 1.35×, based on both the queue and the actual delay. You can play with this in the [simulator](https://sadrazkh.github.io/Hamzaban/#sim).

</details>

<details>
<summary><b>Does the dub keep the film's music and effects?</b></summary>
<br/>

Yes. There are three modes:

- **5.1 films**: dialogue lives in the center channel, so only that channel is dropped and the music and effects stay untouched. (default)
- **Stereo, voice‑over style**: the original is ducked automatically whenever the dub speaks. (default for stereo)
- **AI dialogue removal**: UVR MDX‑Net separates the dialogue from the music. Better result, slower.

</details>

<details>
<summary><b>How is translation quality protected?</b></summary>
<br/>

- Persian speech uses **Nava** (a Persian fine‑tune of Whisper) and is cut at real pauses, because fine‑tuned models give unreliable word timestamps and no punctuation.
- The translator gets **one sentence at a time** by default. Context made pronouns slightly better, but the 1.8B model occasionally translated the context instead of the line, so it is opt‑in (`TRANSLATE_WITH_CONTEXT` in `hamzaban/config.py`).
- Guards retry a line without context if its translation is suspiciously long or copies a neighbour's.
- The translator is warmed up while speech recognition runs, so the first GPU batch doesn't stall.

</details>

## Screenshots

| Cinema | Live translation |
|:---:|:---:|
| <img src="docs/screenshots/en/movie.png" width="100%"/> | <img src="docs/screenshots/en/live.png" width="100%"/> |
| **Live conversation** | **Model manager** |
| <img src="docs/screenshots/en/live-feed.png" width="100%"/> | <img src="docs/screenshots/en/models.png" width="100%"/> |

<sub>The same screens in Persian (right‑to‑left) are in <a href="README.fa.md">README.fa.md</a>.</sub>

## Install and run

Requirements: **Windows 10/11**, **Python 3.12** and **FFmpeg**. A GPU is optional but makes movie processing several times faster.

```powershell
winget install Python.Python.3.12 Gyan.FFmpeg
git clone https://github.com/sadrazkh/Hamzaban.git
cd Hamzaban
.\run.bat
```

On first run, `run.bat` creates the Python environment and downloads the required models (about 3 GB). Add optional models later from **Models & settings** inside the app.
Use `.\run.bat --browser` to open the same interface in your browser instead of a desktop window.
Switch the language at the bottom of the sidebar. It defaults to your system language.

<details>
<summary><b>Manual setup (for development)</b></summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python scripts\download_models.py --required   # or --list to see everything
.\.venv\Scripts\python app.py
```

Quick checks without the UI:

```powershell
.\.venv\Scripts\python scripts\smoke_test.py path\to\movie.mp4 --tgt fa          # the whole movie pipeline
.\.venv\Scripts\python scripts\live_test.py  path\to\audio.mp3 --src en --tgt fa  # live mode, fed from a file
.\.venv\Scripts\python scripts\smoke_test.py --mt-only "Hello, how are you?"
```

</details>

<details>
<summary><b>Hardware acceleration</b></summary>
<br/>

- **Speech to text** runs on CTranslate2 with **CUDA 12 + cuDNN 9**. If they are missing, it falls back to the CPU (int8) automatically.
- **Translation** runs on llama.cpp with **Vulkan**, so it works on NVIDIA, AMD and Intel GPUs. On laptops with two GPUs, the stronger one is picked.
- **Text to speech** runs on the CPU, faster than real time.

</details>

## Models

Select, download (resumable, size‑verified), cancel or delete each one from **Models & settings ▸ Model manager**.

| Part | Model | Size | Required |
|---|---|---:|:---:|
| Speech to text (99 languages) | [whisper‑large‑v3‑turbo](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) (CTranslate2) | 1.6 GB | ✅ |
| Persian speech to text | [Nava](https://huggingface.co/Nimruz/Nava-ct2) | 1.6 GB | |
| Translation (33 languages) | [HY‑MT1.5‑1.8B](https://huggingface.co/tencent/HY-MT1.5-1.8B-GGUF) Q4_K_M | 1.1 GB | ✅ |
| Translation runtime | [llama.cpp](https://github.com/ggml-org/llama.cpp) (Vulkan) | 39 MB | ✅ |
| Sentence detection | [Silero VAD](https://github.com/snakers4/silero-vad) v5 | 2 MB | ✅ |
| Dialogue separation | [UVR MDX‑Net Inst HQ3](https://github.com/k2-fsa/sherpa-onnx/releases/tag/source-separation-models) | 67 MB | |
| Persian voices | [Piper](https://huggingface.co/rhasspy/piper-voices): Amir, Gyro, Ganji, Haaniye | 67 MB each | Amir |
| English voices | Piper: Lessac, Amy | 67 MB each | Lessac |

> [!IMPORTANT]
> The models are not part of this repository and each has its own license. HY‑MT, for example, uses the *Tencent HY Community License*. Check each model's license before any commercial use.

## Player shortcuts

| Key | Action |
|:---:|---|
| <kbd>Space</kbd> | Play / pause |
| <kbd>←</kbd> <kbd>→</kbd> | Back / forward 5 s (mirrored in the Persian UI) |
| <kbd>D</kbd> | Switch original ⇄ dub |
| <kbd>S</kbd> | Subtitles: off → original → translation → both |
| <kbd>F</kbd> | Fullscreen |
| <kbd>Esc</kbd> | Close the player |

Deep link: `#play/<job-id>/<seconds>/<both|tgt|src|off>` opens the player at that moment. Add `?lang=en` or `?lang=fa` to force a language.

## Roadmap

- [x] Bilingual subtitles and movie dubbing that keeps the music (5.1 / ducking / UVR)
- [x] Pipelined live translation from microphone, system audio or a file
- [x] In‑app model manager with resumable, verified downloads
- [x] MKV export with multiple audio and subtitle tracks
- [x] Bilingual interface (English / Persian), translation in both directions
- [ ] **Keep the actor's voice** (voice cloning)
- [ ] A different voice per character (speaker diarisation)
- [ ] Watch while processing (start playback before the job finishes)
- [ ] Subtitle editor: fix a translation and rebuild that line's dub
- [ ] Android (sherpa‑onnx + llama.cpp)
- [ ] Echo cancellation when the dub and system audio share an output

<details>
<summary><b>Project structure</b></summary>

```
app.py                       desktop window (pywebview) + local server
run.bat                      first-run setup + launch
hamzaban/
  server.py                  REST API, WebSocket events, media streaming with HTTP Range
  movie.py                   movie job queue and stages
  live.py                    pipelined live translation
  catalog.py, downloader.py  model catalog, resumable verified downloads
  media.py                   ffmpeg / ffprobe
  audio_io.py                microphone, system audio (WASAPI loopback), file input, playback
  engines/                   asr · mt · tts · vad · separation
web/                         UI (HTML/CSS/JS, no build step) · i18n.js holds every string
scripts/                     model download, tests, screenshots
docs/                        GitHub Pages site
```

</details>

## Credits

[faster‑whisper](https://github.com/SYSTRAN/faster-whisper) ·
[sherpa‑onnx](https://github.com/k2-fsa/sherpa-onnx) ·
[llama.cpp](https://github.com/ggml-org/llama.cpp) ·
[HY‑MT](https://huggingface.co/tencent/HY-MT1.5-1.8B) ·
[Piper](https://github.com/rhasspy/piper) ·
[Nava](https://huggingface.co/Nimruz/Nava) ·
[pywebview](https://pywebview.flowrl.com/) ·
[FFmpeg](https://ffmpeg.org/)

## License

Hamzaban's code is released under the [MIT License](LICENSE). The models it downloads are not part of this repository and keep their own licenses (see [Models](#models)).
