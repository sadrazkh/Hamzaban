/* UI strings in Persian and English. t("key", {vars}) picks the current language. */
"use strict";

const I18N = {
  fa: {
    "brand.sub": "مترجم آفلاین صوتی",
    "nav.movie": "سینما", "nav.live": "ترجمه زنده", "nav.settings": "مدل‌ها و تنظیمات",
    "sys.checking": "در حال بررسی…", "sys.engine": "موتور ترجمه", "sys.foot": "۱۰۰٪ روی دستگاه خودت · بدون اینترنت",
    "sys.no_gpu": "بدون کارت گرافیک · CPU", "sys.engines_active": "موتورها آماده و فعال", "sys.models_ready": "مدل‌ها آماده", "sys.models_missing": "مدل‌ها کامل نیستند",
    "lang.ui": "زبان", "lang.auto": "تشخیص خودکار", "lang.auto_short": "خودکار", "arrow": "←",

    "movie.title": "سینما", "movie.sub": "فیلم را بده؛ زیرنویس و دوبله‌اش را همین‌جا، بدون اینترنت تحویل بگیر.",
    "drop.title": "فیلم را اینجا رها کن", "drop.pick": "انتخاب فیلم",
    "opt.src": "زبان فیلم", "opt.tgt": "ترجمه به", "opt.voice": "صدای دوبلور", "opt.bg": "صدای پس‌زمینه", "opt.dub": "ساخت دوبله",
    "bg.auto": "خودکار (پیشنهادی)", "bg.duck": "کم‌کردن صدای اصلی", "bg.separate": "حذف دیالوگ اصلی (کندتر)",
    "opt.pace": "سرعت دوبله", "pace.normal": "معمولی", "pace.gentle": "آرام (برای سالمندان)",
    "opt.mt": "مترجم", "mt.local": "آفلاین (HY-MT)", "mt.gemini": "Gemini (آنلاین، بهتر)", "mt.gemini_nokey": "Gemini (کلید API لازم است)",
    "voice.offline": "صداهای آفلاین", "voice.gemini": "Gemini (آنلاین)",
    "job.warn_gemini": "ترجمه آفلاین انجام شد، چون Gemini در دسترس نبود ({e})",
    "gem.title": "Google Gemini (اختیاری، آنلاین)", "gem.off": "خاموش", "gem.on": "کلید ثبت شده {hint}",
    "gem.note": "ترجمه‌ی بهتر و صدای دوبله‌ی خیلی طبیعی‌تر، با کلید API خودت از Google AI Studio. فقط متن زیرنویس به Google فرستاده می‌شود؛ تصویر و صدا از این سیستم بیرون نمی‌روند. موتورهای آفلاین پیش‌فرض می‌مانند و برای هر فیلم خودت انتخاب می‌کنی.",
    "gem.key": "کلید API", "gem.save": "ذخیره", "gem.remove": "حذف کلید", "gem.get_key": "کلید رایگان را اینجا بساز:",
    "gem.key_saved": "کلید ثبت شده ({hint}). برای عوض کردن، کلید تازه را بچسبان", "gem.saved": "کلید ذخیره شد. حالا «آزمایش اتصال» را بزن.",
    "gem.confirm_remove": "کلید Gemini از این سیستم حذف شود؟",
    "gem.tts_model": "مدل صدا", "gem.tts_lite": "Flash-Lite TTS (ارزان‌تر)", "gem.tts_flash": "Flash TTS (بهترین کیفیت)",
    "gem.text_model": "مدل ترجمه", "gem.text_lite": "3.5 Flash-Lite (سریع و ارزان)", "gem.text_flash": "3.8 Flash (قوی‌تر)",
    "gem.style": "لحن گوینده", "gem.listen": "شنیدن صداها", "gem.check": "بررسی", "gem.test": "آزمایش اتصال",
    "gem.testing": "در حال آزمایش…", "gem.test_ok": "کار می‌کند · ترجمه {text} ثانیه · صدا {tts} ثانیه",
    "gem.cost": "سطح رایگان Gemini محدودیت روزانه دارد (اعدادش را در AI Studio ببین). با فعال کردن پرداخت، صدای یک ساعت دوبله با Flash-Lite حدود ۰٫۵ دلار است (قیمت ۲۰۲۶). جمله‌هایی که یک بار ساخته شده‌اند ذخیره می‌شوند و دوباره هزینه ندارند.",
    "lib.title": "کتابخانه", "lib.count": "{n} فیلم", "lib.empty1": "هنوز فیلمی اضافه نکرده‌ای.", "lib.empty2": "اولین فیلم را انتخاب کن تا زیرنویس و دوبله ساخته شود.",
    "voice.none": "صدایی برای این زبان نیست", "gender.m": "مرد", "gender.f": "زن",

    "stage.prepare": "آماده‌سازی", "stage.transcribe": "تبدیل گفتار به متن", "stage.translate": "ترجمه", "stage.dub": "ساخت دوبله", "stage.mix": "میکس صدا",
    "job.queued": "در صف", "job.processing": "در حال پردازش", "job.done": "آماده", "job.error": "خطا", "job.cancelled": "لغو شد",
    "job.subs": "زیرنویس", "job.dub": "دوبله", "job.lines": "{n} جمله", "job.exporting": "ساخت فایل {p}٪",
    "btn.play": "پخش", "btn.export": "خروجی", "btn.redub": "دوبلهٔ دوباره", "btn.close": "بستن", "btn.cancel": "لغو", "btn.retry": "دوباره", "btn.reveal": "نمایش فایل در پوشه",
    "btn.delete": "حذف", "btn.show": "نمایش", "btn.play_dub": "پخش دوبله", "btn.back": "بازگشت", "btn.clear": "پاک کردن",
    "confirm.delete_job": "«{title}» از کتابخانه حذف شود؟\nزیرنویس و دوبله‌ی ساخته‌شده پاک می‌شوند؛ خود فیلم دست نمی‌خورد.",
    "toast.engine_down": "ارتباط با موتور برقرار نشد: {e}", "toast.use_button": "در حالت مرورگر از دکمه‌ی «انتخاب فیلم» استفاده کن.",
    "prompt.path": "مسیر کامل فایل ویدیو را وارد کن:", "toast.queued": "فیلم به صف پردازش اضافه شد.",
    "toast.exported": "فایل ساخته شد.", "toast.redub_queued": "دوبلهٔ جدید در صف ساخت است.",
    "exp.title": "خروجی گرفتن", "exp.go": "ساخت فایل", "exp.running": "در حال ساخت… {p}٪", "exp.done": "کنار فیلم اصلی ذخیره شد:",
    "exp.mp4": "MP4 برای تلویزیون", "exp.mp4_desc": "فقط تصویر و دوبله، در فرمتی که تقریباً هر تلویزیون و گوشی‌ای پخش می‌کند. روی فلش بریز و روی تلویزیون بازش کن.",
    "exp.mkv": "MKV کامل", "exp.mkv_desc": "دوبله، صدای اصلی و هر دو زیرنویس در یک فایل؛ برای VLC، Kodi و بیشتر تلویزیون‌های هوشمند.",
    "exp.burn": "زیرنویس ترجمه روی تصویر", "exp.burn_desc": "روی هر تلویزیونی دیده می‌شود. تصویر دوباره ساخته می‌شود، پس بیشتر طول می‌کشد.",
    "exp.no_dub": "این فیلم دوبله ندارد؛ فایل با صدای اصلی ساخته می‌شود.",
    "redub.title": "دوبلهٔ دوباره", "redub.go": "ساخت دوبله",
    "redub.desc": "فقط دوبله دوباره ساخته می‌شود و ترجمه همان می‌ماند، مگر مترجم دیگری انتخاب کنی. جمله‌هایی که Gemini قبلاً گفته دوباره هزینه ندارند.",
    "toast.export_failed": "ساخت فایل ناموفق بود: {e}", "toast.play_failed": "پخش نشد: {e}",
    "toast.dub_ready": "دوبله آماده شد؛ از دکمه‌ی «دوبله» پخشش کن.", "toast.live_error": "ترجمه زنده: {e}",
    "toast.devices_failed": "فهرست دستگاه‌های صوتی دریافت نشد: {e}", "toast.select_models": "اول مدل‌هایی را که می‌خواهی تیک بزن.",
    "toast.after_restart": "بعد از اجرای دوباره‌ی برنامه اعمال می‌شود.", "toast.model_installed": "«{title}» نصب شد.",

    "player.transcript": "متن فیلم", "player.toggle_side": "متن کامل", "player.lines": "{n} جمله",
    "player.preparing": "در حال آماده‌سازی تصویر…", "player.novideo_wait": "تصویر در حال آماده‌سازی است؛ فعلاً صدا و زیرنویس پخش می‌شود.",
    "player.no_video": "این فایل تصویر ندارد.", "player.video_error": "این تصویر در پخش‌کننده باز نشد؛ فقط صدا و زیرنویس پخش می‌شود.",
    "player.back5": "۵ ثانیه عقب", "player.fwd5": "۵ ثانیه جلو", "player.orig": "صدای اصلی", "player.dub": "دوبله",
    "player.sub_off": "بدون زیرنویس", "player.sub_src": "اصلی", "player.sub_tgt": "ترجمه", "player.sub_both": "هر دو",
    "player.sub_size": "اندازه زیرنویس", "player.full": "تمام‌صفحه", "player.processing": "پردازش",

    "live.title": "ترجمه زنده", "live.sub": "حرف بزن یا صدای سیستم را بده؛ جمله‌به‌جمله ترجمه و دوبله می‌شود.",
    "live.mic": "میکروفون", "live.system": "صدای سیستم", "live.input": "دستگاه ورودی", "live.from": "از", "live.to": "به",
    "live.swap": "جابه‌جا کردن زبان‌ها", "live.voice": "صدای دوبلور", "live.output": "خروجی صدا",
    "live.dub": "پخش صوتی ترجمه", "live.half": "وقتی دوبله پخش می‌شود، گوش نده",
    "live.idle": "برای شروع بزن", "live.starting": "در حال آماده‌سازی موتورها…", "live.running": "در حال گوش دادن؛ حرف بزن",
    "live.listening": "در حال شنیدن…", "live.translating": "در حال ترجمه…", "live.playing": "پخش",
    "live.hint_system": "صدای سیستم و دوبله روی یک خروجی‌اند و دوبله دوباره ضبط می‌شود. خروجی را روی هدفون یا دستگاه دیگری بگذار، یا پخش صوتی را خاموش کن.",
    "live.hint_mic": "برای جلوگیری از اکو، بهتر است با هدفون استفاده کنی.",
    "stats.sentences": "جمله", "stats.latency": "تأخیر متوسط", "stats.queue": "در صف",
    "feed.title": "گفتگو", "feed.empty": "جمله‌ها اینجا ظاهر می‌شوند.", "dev.default": "(پیش‌فرض)",

    "settings.title": "مدل‌ها و تنظیمات", "settings.sub": "همه‌چیز روی همین سیستم اجرا می‌شود. این‌جا وضعیت مدل‌ها و سخت‌افزار را می‌بینی.",
    "hw.title": "سخت‌افزار", "hw.gpu_toggle": "استفاده از کارت گرافیک (بعد از اجرای دوباره)", "hw.gpu": "کارت گرافیک", "hw.not_found": "پیدا نشد",
    "hw.on": "فعال", "hw.off": "غیرفعال", "hw.asr": "گفتار به متن", "hw.mt": "ترجمه", "hw.running": "در حال اجرا",
    "hw.mt_off": "خاموش (با اولین ترجمه روشن می‌شود)", "hw.ffmpeg_ok": "پیدا شد", "hw.ffmpeg_missing": "پیدا نشد؛ winget install Gyan.FFmpeg",
    "dev.gpu": "کارت گرافیک", "dev.cpu": "پردازنده", "dev.not_loaded": "هنوز بارگذاری نشده",
    "paths.app": "پوشه‌ی برنامه", "paths.models": "مدل‌ها", "paths.data": "داده‌ها",
    "models.title": "مدیریت مدل‌ها", "models.note": "هر مدلی را که لازم داری تیک بزن و دانلود کن. دانلود نیمه‌کاره بعداً از همان‌جا ادامه پیدا می‌کند.",
    "models.selall": "انتخاب همه‌ی نصب‌نشده‌ها", "models.download": "دانلود انتخاب‌شده‌ها", "models.selected": "{n} مورد · {size}",
    "models.free": "فضای آزاد دیسک: {size}", "models.installed": "نصب شده", "models.not_installed": "نصب نشده", "models.queued": "در صف دانلود",
    "models.progress": "{pct}٪ · {done} از {total}", "models.speed": "{n} مگ/ثانیه", "models.eta_min": " · {n} دقیقه مانده", "models.eta_sec": " · {n} ثانیه مانده",
    "models.required": "لازم", "models.select": "انتخاب",
    "confirm.delete_model": "«{title}» حذف شود؟ {size} آزاد می‌شود و هر وقت خواستی دوباره دانلودش کن.",
    "group.asr": "گفتار به متن", "group.mt": "ترجمه", "group.tts": "صدای دوبلور", "group.core": "موتورها و ابزارها",
    "banner.downloading": "در حال دانلود مدل‌های لازم…", "banner.need": "برای شروع، چند مدل لازم است",
    "banner.get": "دانلود موارد لازم", "banner.manual": "انتخاب دستی", "banner.details": "جزئیات",
    "how.title": "چطور کار می‌کند", "how.vad": "تشخیص گفتار", "how.asr": "گفتار به متن", "how.mt": "ترجمه", "how.tts": "متن به گفتار",
    "unit.gb": "{n} گیگ", "unit.mb": "{n} مگ", "unit.s": "{n} ث",
    "err.file_not_found": "فایل پیدا نشد", "err.model_required": "این مدل برای کار برنامه لازم است",
    "err.no_audio": "این فایل هیچ صدایی ندارد", "err.interrupted": "برنامه وسط پردازش بسته شد",
    "err.busy": "این فیلم الان در حال پردازش یا ساخت فایل است", "err.no_translation": "این فیلم هنوز ترجمه ندارد",
    "err.gemini_no_key": "کلید Gemini ثبت نشده؛ در «مدل‌ها و تنظیمات» اضافه‌اش کن", "err.gemini_auth": "Gemini کلید API را نپذیرفت",
    "err.gemini_limit": "به سقف استفاده از Gemini رسیدی. جمله‌های ساخته‌شده ذخیره‌اند؛ بعداً «دوبلهٔ دوباره» را بزن",
    "err.gemini_failed": "درخواست به Gemini ناموفق بود",
  },

  en: {
    "brand.sub": "Offline voice translator",
    "nav.movie": "Cinema", "nav.live": "Live translation", "nav.settings": "Models & settings",
    "sys.checking": "Checking…", "sys.engine": "Translation engine", "sys.foot": "100% on your device · no internet",
    "sys.no_gpu": "No GPU · CPU", "sys.engines_active": "Engines ready and running", "sys.models_ready": "Models ready", "sys.models_missing": "Models incomplete",
    "lang.ui": "Language", "lang.auto": "Auto-detect", "lang.auto_short": "Auto", "arrow": "→",

    "movie.title": "Cinema", "movie.sub": "Drop in a movie and get subtitles and a dub, right here, offline.",
    "drop.title": "Drop a movie here", "drop.pick": "Choose a movie",
    "opt.src": "Movie language", "opt.tgt": "Translate to", "opt.voice": "Dub voice", "opt.bg": "Background audio", "opt.dub": "Create dub",
    "bg.auto": "Automatic (recommended)", "bg.duck": "Lower the original", "bg.separate": "Remove original dialogue (slower)",
    "opt.pace": "Dub pace", "pace.normal": "Normal", "pace.gentle": "Gentle (for older viewers)",
    "opt.mt": "Translator", "mt.local": "Offline (HY-MT)", "mt.gemini": "Gemini (online, better)", "mt.gemini_nokey": "Gemini (needs an API key)",
    "voice.offline": "Offline voices", "voice.gemini": "Gemini (online)",
    "job.warn_gemini": "Translated offline because Gemini was unavailable ({e})",
    "gem.title": "Google Gemini (optional, online)", "gem.off": "Off", "gem.on": "Key saved {hint}",
    "gem.note": "Better translation and far more natural dub voices, with your own Google AI Studio API key. Only subtitle text is sent to Google; video and audio never leave this computer. The offline engines stay the default, and you choose per movie.",
    "gem.key": "API key", "gem.save": "Save", "gem.remove": "Remove key", "gem.get_key": "Create a free key at",
    "gem.key_saved": "Key saved ({hint}). Paste a new one to replace it", "gem.saved": "Key saved. Now press “Test connection”.",
    "gem.confirm_remove": "Remove the Gemini key from this computer?",
    "gem.tts_model": "Voice model", "gem.tts_lite": "Flash-Lite TTS (cheaper)", "gem.tts_flash": "Flash TTS (best quality)",
    "gem.text_model": "Translation model", "gem.text_lite": "3.5 Flash-Lite (fast, cheap)", "gem.text_flash": "3.8 Flash (stronger)",
    "gem.style": "Voice direction", "gem.listen": "Listen to the voices", "gem.check": "Check", "gem.test": "Test connection",
    "gem.testing": "Testing…", "gem.test_ok": "Works · translation {text} s · voice {tts} s",
    "gem.cost": "Gemini's free tier has daily limits (AI Studio shows them). With billing on, the voice for an hour of dub costs about $0.50 with Flash-Lite (2026 prices). Lines spoken once are saved and never paid for again.",
    "lib.title": "Library", "lib.count": "{n} movies", "lib.empty1": "No movies yet.", "lib.empty2": "Choose your first movie to create subtitles and a dub.",
    "voice.none": "No voice for this language", "gender.m": "male", "gender.f": "female",

    "stage.prepare": "Preparing", "stage.transcribe": "Speech to text", "stage.translate": "Translating", "stage.dub": "Creating dub", "stage.mix": "Mixing audio",
    "job.queued": "Queued", "job.processing": "Processing", "job.done": "Ready", "job.error": "Error", "job.cancelled": "Cancelled",
    "job.subs": "Subtitles", "job.dub": "Dub", "job.lines": "{n} lines", "job.exporting": "Exporting {p}%",
    "btn.play": "Play", "btn.export": "Export", "btn.redub": "Re-dub", "btn.close": "Close", "btn.cancel": "Cancel", "btn.retry": "Retry", "btn.reveal": "Show in folder",
    "btn.delete": "Delete", "btn.show": "Show", "btn.play_dub": "Play dub", "btn.back": "Back", "btn.clear": "Clear",
    "confirm.delete_job": "Remove “{title}” from the library?\nIts subtitles and dub are deleted; the movie itself is not touched.",
    "toast.engine_down": "Could not reach the engine: {e}", "toast.use_button": "In browser mode, use the “Choose a movie” button.",
    "prompt.path": "Full path of the video file:", "toast.queued": "Movie added to the queue.",
    "toast.exported": "File created.", "toast.redub_queued": "The new dub is queued.",
    "exp.title": "Export", "exp.go": "Create file", "exp.running": "Creating… {p}%", "exp.done": "Saved next to the original movie:",
    "exp.mp4": "MP4 for TV", "exp.mp4_desc": "Just the picture and the dub, in a format almost every TV and phone plays. Copy it to a USB stick and open it on the TV.",
    "exp.mkv": "Full MKV", "exp.mkv_desc": "Dub, original audio and both subtitles in one file. For VLC, Kodi and most smart TVs.",
    "exp.burn": "Burn translated subtitles into the picture", "exp.burn_desc": "Visible on any TV. The video is re-encoded, so it takes longer.",
    "exp.no_dub": "This movie has no dub, so the file gets the original audio.",
    "redub.title": "Re-dub", "redub.go": "Rebuild dub",
    "redub.desc": "Only the dub is rebuilt and the translation is kept, unless you pick another translator. Lines Gemini has already spoken are reused for free.",
    "toast.export_failed": "Export failed: {e}", "toast.play_failed": "Could not play: {e}",
    "toast.dub_ready": "The dub is ready. Switch to it with the “Dub” button.", "toast.live_error": "Live translation: {e}",
    "toast.devices_failed": "Could not list audio devices: {e}", "toast.select_models": "Tick the models you want first.",
    "toast.after_restart": "Takes effect after restarting the app.", "toast.model_installed": "“{title}” installed.",

    "player.transcript": "Transcript", "player.toggle_side": "Transcript", "player.lines": "{n} lines",
    "player.preparing": "Preparing video…", "player.novideo_wait": "The video is still being prepared; audio and subtitles play meanwhile.",
    "player.no_video": "This file has no video.", "player.video_error": "This video could not be opened; only audio and subtitles will play.",
    "player.back5": "Back 5 s", "player.fwd5": "Forward 5 s", "player.orig": "Original", "player.dub": "Dub",
    "player.sub_off": "Off", "player.sub_src": "Original", "player.sub_tgt": "Translation", "player.sub_both": "Both",
    "player.sub_size": "Subtitle size", "player.full": "Fullscreen", "player.processing": "Processing",

    "live.title": "Live translation", "live.sub": "Speak, or feed it your system audio; it is translated and dubbed sentence by sentence.",
    "live.mic": "Microphone", "live.system": "System audio", "live.input": "Input device", "live.from": "From", "live.to": "To",
    "live.swap": "Swap languages", "live.voice": "Dub voice", "live.output": "Audio output",
    "live.dub": "Speak the translation", "live.half": "Don't listen while the dub is playing",
    "live.idle": "Tap to start", "live.starting": "Starting engines…", "live.running": "Listening. Go ahead and speak",
    "live.listening": "Listening…", "live.translating": "Translating…", "live.playing": "Playing",
    "live.hint_system": "System audio and the dub share one output, so the dub gets captured again. Send the dub to headphones or another device, or turn spoken output off.",
    "live.hint_mic": "Use headphones to avoid echo.",
    "stats.sentences": "sentences", "stats.latency": "avg. latency", "stats.queue": "queued",
    "feed.title": "Conversation", "feed.empty": "Sentences will appear here.", "dev.default": "(default)",

    "settings.title": "Models & settings", "settings.sub": "Everything runs on this computer. Here you can see your models and hardware.",
    "hw.title": "Hardware", "hw.gpu_toggle": "Use the GPU (after restart)", "hw.gpu": "GPU", "hw.not_found": "Not found",
    "hw.on": "Enabled", "hw.off": "Disabled", "hw.asr": "Speech to text", "hw.mt": "Translation", "hw.running": "running",
    "hw.mt_off": "Off (starts with the first translation)", "hw.ffmpeg_ok": "Found", "hw.ffmpeg_missing": "Not found: winget install Gyan.FFmpeg",
    "dev.gpu": "GPU", "dev.cpu": "CPU", "dev.not_loaded": "Not loaded yet",
    "paths.app": "App folder", "paths.models": "Models", "paths.data": "Data",
    "models.title": "Model manager", "models.note": "Tick the models you need and download them. Interrupted downloads resume where they left off.",
    "models.selall": "Select everything not installed", "models.download": "Download selected", "models.selected": "{n} selected · {size}",
    "models.free": "Free disk space: {size}", "models.installed": "Installed", "models.not_installed": "Not installed", "models.queued": "Waiting to download",
    "models.progress": "{pct}% · {done} of {total}", "models.speed": "{n} MB/s", "models.eta_min": " · {n} min left", "models.eta_sec": " · {n} s left",
    "models.required": "Required", "models.select": "Select",
    "confirm.delete_model": "Delete “{title}”? This frees {size}; you can download it again any time.",
    "group.asr": "Speech to text", "group.mt": "Translation", "group.tts": "Dub voices", "group.core": "Engines & tools",
    "banner.downloading": "Downloading the required models…", "banner.need": "A few models are needed to get started",
    "banner.get": "Download required", "banner.manual": "Choose manually", "banner.details": "Details",
    "how.title": "How it works", "how.vad": "Speech detection", "how.asr": "Speech to text", "how.mt": "Translation", "how.tts": "Text to speech",
    "unit.gb": "{n} GB", "unit.mb": "{n} MB", "unit.s": "{n} s",
    "err.file_not_found": "File not found", "err.model_required": "This model is required by the app",
    "err.no_audio": "This file has no audio", "err.interrupted": "The app was closed while processing",
    "err.busy": "This movie is busy processing or exporting", "err.no_translation": "This movie has no translation yet",
    "err.gemini_no_key": "No Gemini API key yet. Add one in Models & settings", "err.gemini_auth": "Gemini did not accept the API key",
    "err.gemini_limit": "Gemini's usage limit was reached. Finished lines are saved; press Re-dub later",
    "err.gemini_failed": "The Gemini request failed",
  },
};

let LANG = (() => {
  const q = new URLSearchParams(location.search).get("lang");
  if (q === "fa" || q === "en") {
    try { localStorage.setItem("hz.lang", JSON.stringify(q)); } catch {}
    return q;
  }
  try {
    const s = JSON.parse(localStorage.getItem("hz.lang"));
    if (s === "fa" || s === "en") return s;
  } catch {}
  return (navigator.language || "").toLowerCase().startsWith("fa") ? "fa" : "en";
})();

function t(key, vars) {
  let s = (I18N[LANG] && I18N[LANG][key]) ?? I18N.en[key] ?? key;
  if (vars) s = s.replace(/\{(\w+)\}/g, (_, k) => (vars[k] ?? ""));
  return s;
}

/** Translate an error that may be a known code ("err.no_audio" or "no_audio"). */
function tErr(msg) {
  if (!msg) return "";
  const k = msg.startsWith("err.") ? msg : "err." + msg;
  return I18N[LANG][k] ? t(k) : msg;
}

function applyI18n(root = document) {
  document.documentElement.lang = LANG;
  document.documentElement.dir = LANG === "fa" ? "rtl" : "ltr";
  root.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
  root.querySelectorAll("[data-i18n-title]").forEach((el) => (el.title = t(el.dataset.i18nTitle)));
}
