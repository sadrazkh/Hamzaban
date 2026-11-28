# Changelog · تغییرات

## [0.1.0] — 2026-11-28

First public prototype · نخستین نسخه‌ی عمومی (نمونه‌ی اولیه)

### English

**Install:** download `Hamzaban-v0.1.0.zip` below, unzip it and run `run.bat` (Windows 10/11 with Python 3.12 and FFmpeg: `winget install Python.Python.3.12 Gyan.FFmpeg`). The first run downloads the required models, about 3 GB. They are not in the ZIP.

**Cinema**
- Subtitles (original and translated) and a dub for any movie, mixed over the film's own music: drops the dialogue channel of 5.1 films, ducks the original under the dub in stereo, or removes the dialogue with UVR.
- Its own player: switch original ⇄ dub with <kbd>D</kbd>, bilingual subtitles, the full transcript beside the picture.
- **Export for the TV:** *MP4 for TV* is one H.264 video and one AAC audio track, which almost every TV, phone and set‑top box plays. Subtitles can be burned into the picture. *Full MKV* keeps the dub, the original audio and both subtitles. Exports run in the background with progress.
- **Gentle dub pace** for older viewers: a little slower and never rushed past 1.2×. A long line runs a moment late instead and catches up in the next pause.
- **Re‑dub** a finished movie with another voice, pace or background mode, without transcribing and translating it again.

**Live translation**
- From the microphone, system audio or a file, sentence by sentence and pipelined. On a laptop with a 4 GB GPU the dub starts 0.5–1.3 s after each sentence ends.

**App**
- The whole interface in English and Persian (LTR and RTL). Translation in both directions: 33 languages for translation, 99 for speech recognition.
- Model manager: pick, download (resumable and size‑checked), cancel and delete each model.
- Fully offline after the one‑time model download.

**Known limitations**
- One fixed voice per dub: no voice cloning yet, and every character speaks with the same voice.
- The demo clips use synthetic voices. Test with your own films and speech.
- Not yet tested in the field: AI dialogue removal (UVR), and live mode with a real microphone or system audio.
- Windows only. With a 4 GB GPU, run one copy of the app at a time.

### فارسی

**نصب:** فایل `Hamzaban-v0.1.0.zip` را از پایین همین صفحه دانلود کن، از حالت فشرده دربیاور و `run.bat` را اجرا کن (ویندوز ۱۰/۱۱ با پایتون ۳.۱۲ و FFmpeg: `winget install Python.Python.3.12 Gyan.FFmpeg`). بار اول مدل‌های لازم دانلود می‌شوند، حدود ۳ گیگ. مدل‌ها داخل ZIP نیستند.

**سینما**
- زیرنویس (اصلی و ترجمه) و دوبله برای هر فیلمی، میکس‌شده با موسیقی خود فیلم: در فیلم‌های ۵.۱ کانال دیالوگ حذف می‌شود، در استریو صدای اصلی زیر دوبله کم می‌شود، یا دیالوگ با UVR جدا می‌شود.
- پخش‌کننده‌ی اختصاصی: جابه‌جایی صدای اصلی و دوبله با <kbd>D</kbd>، زیرنویس دوزبانه و متن کامل فیلم کنار تصویر.
- **خروجی برای تلویزیون:** *MP4 برای تلویزیون* یک تصویر H.264 و یک صدای AAC دارد که تقریباً هر تلویزیون، گوشی و ست‌تاپ‌باکسی پخش می‌کند. زیرنویس را می‌شود روی تصویر انداخت. *MKV کامل* دوبله، صدای اصلی و هر دو زیرنویس را نگه می‌دارد. ساخت فایل در پس‌زمینه و با نمایش پیشرفت انجام می‌شود.
- **دوبله‌ی آرام** برای سالمندان: کمی آهسته‌تر و هیچ‌وقت تندتر از ۱٫۲ برابر. جمله‌ی بلند به‌جای تند شدن کمی دیرتر تمام می‌شود و در مکث بعدی جبران می‌شود.
- **دوبله‌ی دوباره** برای فیلمِ آماده با صدا، سرعت یا حالت پس‌زمینه‌ی دیگر، بدون تبدیل گفتار و ترجمه‌ی دوباره.

**ترجمه‌ی زنده**
- از میکروفون، صدای سیستم یا فایل، جمله‌به‌جمله و موازی. روی لپ‌تاپی با گرافیک ۴ گیگ، دوبله ۰٫۵ تا ۱٫۳ ثانیه بعد از پایان هر جمله شروع می‌شود.

**برنامه**
- کل رابط کاربری فارسی و انگلیسی (راست‌به‌چپ و چپ‌به‌راست). ترجمه در هر دو جهت: ۳۳ زبان برای ترجمه و ۹۹ زبان برای تشخیص گفتار.
- مدیریت مدل‌ها: انتخاب، دانلود (قابل‌ادامه و با بررسی حجم)، لغو و حذف هر مدل.
- بعد از دانلود یک‌باره‌ی مدل‌ها، کاملاً آفلاین.

**محدودیت‌های فعلی**
- هر دوبله یک صدای ثابت دارد: هنوز تقلید صدا نیست و همه‌ی شخصیت‌ها با یک صدا حرف می‌زنند.
- صدای کلیپ‌های دمو مصنوعی است. با فیلم و صدای واقعی خودت امتحان کن.
- هنوز در عمل تست نشده: حذف دیالوگ با هوش مصنوعی (UVR) و حالت زنده با میکروفون یا صدای سیستم واقعی.
- فقط ویندوز. با کارت گرافیک ۴ گیگ، هر بار فقط یک نسخه از برنامه را باز کن.
