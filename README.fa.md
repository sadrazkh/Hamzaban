<div align="center">

<img src="docs/assets/logo.svg" width="88" alt="لوگوی همزبان" />

# همزبان · Hamzaban

**مترجم صوتی آفلاین و دوبلور فیلم.**<br/>
فیلم را زیرنویس و دوبله می‌کند و حرف زدن را لحظه‌ای ترجمه می‌کند. Whisper · HY‑MT · Piper، صددرصد روی سیستم خودت.

[English](README.md) · **فارسی**

[![دمو و معرفی](https://img.shields.io/badge/▶_دمو_و_معرفی-sadrazkh.github.io%2FHamzaban-5fb4f5?style=for-the-badge)](https://sadrazkh.github.io/Hamzaban/?lang=fa)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white)
![Offline](https://img.shields.io/badge/100%25-offline-2fd5c6)
![Bilingual](https://img.shields.io/badge/UI-English%20%7C%20فارسی-8b7bff)
![GPU](https://img.shields.io/badge/GPU-optional%20(CUDA%20%2F%20Vulkan)-76B900?logo=nvidia&logoColor=white)
![Status](https://img.shields.io/badge/status-prototype-orange)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

<img src="docs/screenshots/fa/player.png" alt="پخش‌کننده‌ی همزبان با دوبله‌ی فارسی و زیرنویس دوزبانه" width="100%" />

</div>

---

## چه کار می‌کند

| | |
|---|---|
| 🎬 **سینما** | فیلم را می‌دهی؛ گفتار را به متن تبدیل می‌کند، ترجمه می‌کند و **زیرنویس** و **دوبله** می‌سازد. در پخش‌کننده‌ی خودش با یک کلید بین صدای اصلی و دوبله جابه‌جا می‌شوی. خروجی MKV هم می‌دهد. |
| 🎙️ **ترجمه زنده** | از میکروفون، صدای سیستم (یوتیوب، تماس، جلسه) یا یک فایل، **جمله‌به‌جمله** ترجمه و پخش می‌کند. وقتی جمله‌ی بعد گفته می‌شود، دوبله‌ی جمله‌ی قبل در حال پخش است. |
| 🌐 **دوزبانه** | کل رابط کاربری **فارسی و انگلیسی** است (راست‌به‌چپ و چپ‌به‌راست) و در هر دو جهت ترجمه می‌کند. ترجمه برای ۳۳ زبان و تشخیص گفتار برای ۹۹ زبان. |
| 🔒 **آفلاین** | بعد از دانلود یک‌باره‌ی مدل‌ها، هیچ چیزی از سیستمت بیرون نمی‌رود. بدون حساب کاربری و بدون اشتراک. |

> [!TIP]
> **کارکردش را ببین:** در [صفحه‌ی معرفی](https://sadrazkh.github.io/Hamzaban/?lang=fa) دو خروجی واقعی و ویرایش‌نشده هست (**انگلیسی ← فارسی** و **فارسی ← انگلیسی**). می‌توانی پخششان کنی، بین صدای اصلی و دوبله جابه‌جا شوی و زیرنویس‌ها را عوض کنی. یک شبیه‌ساز تعاملی از ترجمه‌ی زنده هم آنجاست.

## اعداد واقعی

اندازه‌گیری‌شده روی یک لپ‌تاپ معمولی (Core i7‑11800H، RTX 3050 Ti با ۴ گیگ حافظه):

| | |
|---|---|
| ترجمه‌ی زنده: از پایان جمله تا **شروع پخش دوبله** | **۰٫۵ تا ۱٫۳ ثانیه** |
| ترجمه‌ی یک جمله (HY‑MT روی GPU) | ۰٫۲ تا ۰٫۴ ثانیه (حدود ۱۲۰ توکن در ثانیه) |
| کلیپ ۴۴ ثانیه‌ای انگلیسی ← زیرنویس و دوبله‌ی فارسی | **۱۵ ثانیه** |
| کلیپ ۳۲ ثانیه‌ای فارسی ← زیرنویس و دوبله‌ی انگلیسی | **۱۳ ثانیه** |

## چطور کار می‌کند

```mermaid
flowchart LR
    A["🎧 صدا<br/>میکروفون · سیستم · فیلم"] --> B["✂️ Silero VAD<br/>تشخیص جمله"]
    B --> C["📝 Whisper‑turbo / Nava<br/>گفتار به متن"]
    C --> D["🌐 HY‑MT 1.5 · 1.8B<br/>ترجمه"]
    D --> E["🗣️ Piper<br/>متن به گفتار"]
    E --> F["🔊 پخش زنده"]
    E --> G["🎚️ میکس با موسیقی فیلم"]
    D --> H["💬 زیرنویس SRT"]
```

<details>
<summary><b>ترجمه‌ی زنده چطور «تقریباً همزمان» است؟</b></summary>
<br/>

همه‌ی مراحل موازی کار می‌کنند. جمله‌ی دوم در حال شنیده‌شدن است که جمله‌ی اول ترجمه و پخش می‌شود:

```mermaid
gantt
    dateFormat ss
    axisFormat %S
    section گوینده
    جمله ۱ :s1, 00, 4s
    جمله ۲ :s2, after s1, 5s
    جمله ۳ :s3, after s2, 4s
    section دوبله
    دوبله ۱ :d1, 05, 4s
    دوبله ۲ :d2, 10, 5s
    دوبله ۳ :d3, 14, 4s
```

اگر دوبله عقب بیفتد (مثلاً وقتی ترجمه از اصل طولانی‌تر است)، سرعت پخش بر اساس صف و تأخیر واقعی کم‌کم بالا می‌رود (تا ۱٫۳۵ برابر). در [شبیه‌ساز](https://sadrazkh.github.io/Hamzaban/?lang=fa#sim) می‌توانی امتحانش کنی.

</details>

<details>
<summary><b>صدای موسیقی و افکت فیلم در دوبله حفظ می‌شود؟</b></summary>
<br/>

بله، سه حالت دارد:

- **فیلم‌های ۵.۱**: دیالوگ در کانال وسط است؛ فقط همان کانال حذف می‌شود و موسیقی و افکت دست‌نخورده می‌ماند. (پیش‌فرض)
- **استریو، حالت voice‑over**: هر وقت دوبله حرف می‌زند، صدای اصلی خودکار کم می‌شود. (پیش‌فرض برای استریو)
- **حذف دیالوگ با هوش مصنوعی**: مدل UVR MDX‑Net دیالوگ را از موسیقی جدا می‌کند. کیفیت بهتر، سرعت کمتر.

</details>

<details>
<summary><b>کیفیت ترجمه چطور حفظ می‌شود؟</b></summary>
<br/>

- گفتار فارسی با **Nava** (نسخه‌ی تنظیم‌شده‌ی فارسیِ Whisper) شناخته می‌شود و در مکث‌های واقعی بریده می‌شود، چون مدل‌های تنظیم‌شده زمان کلمه‌ها را دقیق نمی‌دهند و علامت‌گذاری ندارند.
- مترجم به‌طور پیش‌فرض **هر بار یک جمله** می‌گیرد. دادن جمله‌های قبلی ضمیرها را کمی بهتر می‌کرد، ولی مدل ۱٫۸B گاهی به‌جای جمله، زمینه را ترجمه می‌کرد. برای همین اختیاری است (`TRANSLATE_WITH_CONTEXT` در `hamzaban/config.py`).
- اگر ترجمه‌ی یک جمله به‌طور مشکوکی بلند باشد یا از ترجمه‌ی جمله‌ی کناری کپی شده باشد، بدون زمینه دوباره ترجمه می‌شود.
- مترجم هم‌زمان با تشخیص گفتار گرم می‌شود تا اولین درخواست روی GPU معطل نماند.

</details>

## تصاویر

| سینما | ترجمه زنده |
|:---:|:---:|
| <img src="docs/screenshots/fa/movie.png" width="100%"/> | <img src="docs/screenshots/fa/live.png" width="100%"/> |
| **گفتگو در حالت زنده** | **مدیریت مدل‌ها** |
| <img src="docs/screenshots/fa/live-feed.png" width="100%"/> | <img src="docs/screenshots/fa/models.png" width="100%"/> |

<sub>همین صفحه‌ها به انگلیسی (چپ‌به‌راست) در <a href="README.md">README.md</a> هستند.</sub>

## نصب و اجرا

پیش‌نیازها: **Windows 10/11**، **Python 3.12** و **FFmpeg**. کارت گرافیک اختیاری است ولی پردازش فیلم را چند برابر سریع‌تر می‌کند.

```powershell
winget install Python.Python.3.12 Gyan.FFmpeg
git clone https://github.com/sadrazkh/Hamzaban.git
cd Hamzaban
.\run.bat
```

`run.bat` بار اول محیط پایتون را می‌سازد و مدل‌های لازم را دانلود می‌کند (حدود ۳ گیگ). مدل‌های اختیاری را بعداً از **مدل‌ها و تنظیمات** داخل برنامه اضافه کن.
با `.\run.bat --browser` همان رابط در مرورگر باز می‌شود.
زبان رابط را پایین نوار کناری عوض کن؛ پیش‌فرض همان زبان سیستم است.

<details>
<summary><b>نصب دستی (برای توسعه)</b></summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python scripts\download_models.py --required   # یا --list برای دیدن همه
.\.venv\Scripts\python app.py
```

تست‌های سریع بدون رابط کاربری:

```powershell
.\.venv\Scripts\python scripts\smoke_test.py path\to\movie.mp4 --tgt fa          # کل مسیر فیلم
.\.venv\Scripts\python scripts\live_test.py  path\to\audio.mp3 --src en --tgt fa  # حالت زنده از روی فایل
.\.venv\Scripts\python scripts\smoke_test.py --mt-only "Hello, how are you?"
```

</details>

<details>
<summary><b>شتاب سخت‌افزاری</b></summary>
<br/>

- **گفتار به متن** با CTranslate2 روی **CUDA 12 + cuDNN 9** اجرا می‌شود. اگر نبود، خودکار روی CPU (int8) می‌رود.
- **ترجمه** با llama.cpp و **Vulkan** اجرا می‌شود، پس روی کارت‌های NVIDIA، AMD و Intel کار می‌کند. در لپ‌تاپ‌های دوکارته، کارت قوی‌تر خودکار انتخاب می‌شود.
- **متن به گفتار** روی CPU است و از خود گفتار سریع‌تر تولید می‌شود.

</details>

## مدل‌ها

هر کدام را از **مدل‌ها و تنظیمات ▸ مدیریت مدل‌ها** انتخاب، دانلود (با ادامه و بررسی حجم)، لغو یا حذف کن.

| بخش | مدل | حجم | لازم |
|---|---|---:|:---:|
| گفتار به متن (۹۹ زبان) | [whisper‑large‑v3‑turbo](https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo) | ۱٫۶ گیگ | ✅ |
| گفتار به متن فارسی | [Nava](https://huggingface.co/Nimruz/Nava-ct2) | ۱٫۶ گیگ | |
| ترجمه (۳۳ زبان) | [HY‑MT1.5‑1.8B](https://huggingface.co/tencent/HY-MT1.5-1.8B-GGUF) Q4_K_M | ۱٫۱ گیگ | ✅ |
| موتور ترجمه | [llama.cpp](https://github.com/ggml-org/llama.cpp) (Vulkan) | ۳۹ مگ | ✅ |
| تشخیص جمله | [Silero VAD](https://github.com/snakers4/silero-vad) v5 | ۲ مگ | ✅ |
| جداسازی دیالوگ | [UVR MDX‑Net Inst HQ3](https://github.com/k2-fsa/sherpa-onnx/releases/tag/source-separation-models) | ۶۷ مگ | |
| صدای فارسی | [Piper](https://huggingface.co/rhasspy/piper-voices): امیر، جایرو، گنجی، هانیه | ۶۷ مگ هر صدا | امیر |
| صدای انگلیسی | Piper: Lessac، Amy | ۶۷ مگ هر صدا | Lessac |

> [!IMPORTANT]
> مدل‌ها جزو این مخزن نیستند و هر کدام لایسنس خودشان را دارند. مثلاً HY‑MT تحت *Tencent HY Community License* است. پیش از هر استفاده‌ی تجاری، لایسنس هر مدل را بخوان.

## میان‌برهای پخش‌کننده

| کلید | کار |
|:---:|---|
| <kbd>Space</kbd> | پخش / توقف |
| <kbd>←</kbd> <kbd>→</kbd> | ۵ ثانیه جلو / عقب (در رابط فارسی، هم‌جهت با نوار زمان) |
| <kbd>D</kbd> | جابه‌جایی صدای اصلی و دوبله |
| <kbd>S</kbd> | زیرنویس: خاموش، اصلی، ترجمه، هر دو |
| <kbd>F</kbd> | تمام‌صفحه |
| <kbd>Esc</kbd> | بستن پخش‌کننده |

لینک مستقیم: `#play/<job-id>/<ثانیه>/<both|tgt|src|off>` پخش‌کننده را روی همان لحظه باز می‌کند. با `?lang=fa` یا `?lang=en` زبان را تعیین کن.

## نقشه‌ی راه

- [x] زیرنویس دوزبانه و دوبله‌ی فیلم با حفظ موسیقی (۵.۱ / ducking / UVR)
- [x] ترجمه‌ی زنده‌ی موازی از میکروفون، صدای سیستم یا فایل
- [x] مدیریت مدل‌ها داخل برنامه، با دانلود قابل‌ادامه و بررسی‌شده
- [x] خروجی MKV با چند ترک صدا و زیرنویس
- [x] رابط دوزبانه (فارسی / انگلیسی) و ترجمه در هر دو جهت
- [ ] **حفظ تن صدای بازیگر** (voice cloning)
- [ ] صدای جدا برای هر شخصیت (تشخیص گوینده)
- [ ] تماشا هم‌زمان با پردازش
- [ ] ویرایشگر زیرنویس: اصلاح ترجمه و ساخت دوباره‌ی دوبله‌ی همان جمله
- [ ] نسخه‌ی اندروید (sherpa‑onnx + llama.cpp)
- [ ] حذف اکو وقتی دوبله و صدای سیستم روی یک خروجی‌اند

<details>
<summary><b>ساختار پروژه</b></summary>

```
app.py                       پنجره‌ی دسکتاپ (pywebview) + سرور محلی
run.bat                      نصب خودکار بار اول + اجرا
hamzaban/
  server.py                  API، رویدادهای WebSocket، پخش فایل با HTTP Range
  movie.py                   صف و مراحل پردازش فیلم
  live.py                    خط لوله‌ی موازی ترجمه‌ی زنده
  catalog.py, downloader.py  فهرست مدل‌ها، دانلود قابل‌ادامه و بررسی‌شده
  media.py                   ffmpeg / ffprobe
  audio_io.py                میکروفون، صدای سیستم (WASAPI loopback)، ورودی فایل، پخش
  engines/                   asr · mt · tts · vad · separation
web/                         رابط کاربری (HTML/CSS/JS بدون build) · همه‌ی متن‌ها در i18n.js
scripts/                     دانلود مدل، تست‌ها، اسکرین‌شات
docs/                        صفحه‌ی GitHub Pages
```

</details>

## سپاس

[faster‑whisper](https://github.com/SYSTRAN/faster-whisper) ·
[sherpa‑onnx](https://github.com/k2-fsa/sherpa-onnx) ·
[llama.cpp](https://github.com/ggml-org/llama.cpp) ·
[HY‑MT](https://huggingface.co/tencent/HY-MT1.5-1.8B) ·
[Piper](https://github.com/rhasspy/piper) ·
[Nava](https://huggingface.co/Nimruz/Nava) ·
[pywebview](https://pywebview.flowrl.com/) ·
[FFmpeg](https://ffmpeg.org/)

## مجوز

کد همزبان با [مجوز MIT](LICENSE) منتشر شده است. مدل‌هایی که دانلود می‌کند جزو این مخزن نیستند و هر کدام مجوز خودش را دارد.
