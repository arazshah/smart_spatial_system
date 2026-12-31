# QA نمونه طراحی — ۲۰۲۶-۱۲-۱۴

این گزارش فقط prototype HTML با fixture است. هیچ API یا tile provider واقعی، upload یا job production در آن اجرا نمی‌شود و نتیجه به فرانت نهایی/staging تعمیم داده نمی‌شود.

## محیط و روش
Chromium موجود در cache Playwright (chromium-1259)، Node24.20.0، ابزار `bash /home/araz/.codex/skills/playwright/scripts/playwright_cli.sh -s=redesign` با config موقت executablePath؛ Chrome پیش‌فرض نصب نبود، از Chromium موجود استفاده شد. فایل طراحی با `python -m http.server 4180 --bind 127.0.0.1 --directory .planning/design` باز شد. Snapshot قبل interaction خوانده شد؛ سناریوهای تکراری با `run-code` و selectorهای role/name همان snapshot اجرا شدند. این CLI در مسیر فعلی executable نبود و با bash فراخوانی شد؛ هیچ dependency جدید نصب نشد.

## نتایج
| بررسی | نتیجه |
|---|---|
| 14screen × 8state × 5viewport =560 render | پس از اصلاح: صفر overflow پوسته و صفر pageerror |
| viewport | 375×812،768×1024،1280×800،1440×900،1920×1080 |
| Analysis explicit input → Preview | fixture Run فعال؛ این backend approval نیست |
| تغییر query پس از preview | Run غیرفعال (stale) |
| Ctrl+Enter در Error/expired/offline/denied/unknown | Screen همان Analysis؛ Run غیرفعال یا موجود نیست؛ بدون submit |
| draft فارسی پس از همه stateهای فوق و recovery | مقدار `Preserve فارسی draft` حفظ شد |
| dialog Create project | focus داخل؛ پس از12Tab همچنان داخل؛ Escape بسته؛ focus به trigger برگشت |
| Map موبایل | toggle layers و feature table قابل دسترسی؛ انتخاب Area1 در inspector دیده شد |
| 375×812 با context isMobile/hasTouch | maxTouchPoints>0؛ tap لایه‌ها موفق؛ بدون overflow؛ html lang=en/dir=ltr |
| reduced motion | emulateMedia(reducedMotion:reduce) فعال؛ prototype animation تزئینی ندارد |
| بزرگ‌نمایی | CSS zoom200% در Analysis1440 بدون overflow؛ این معادل آزمون browser zoom کامل نیست |

scan560 فقط هندسه و pageerror را می‌سنجد؛ 560 تست پذیرش مستقل یا اثبات semantics همه حالات نیست. اندازه موبایل و touch شبیه‌سازی Chromium هستند، دستگاه فیزیکی آزمایش نشده. browser zoom واقعی200%، screen-reader، آزمون دستی کامل کنتراست تمام کنترل‌ها و تحلیل عملکرد محصول در مرحله QA فرانت واقعی باقی‌اند. Map diagram fixture است؛ basemap200-error، raster واقعی، streaming، OIDC/SMTP و job persistence در این مرحله اثبات نمی‌شوند.

## اصلاح‌های حاصل از QA
دور اول overflow Inspect375 برابر445px داشت؛ min-width/wrapping اصلاح شد، clipping عمومی body استفاده نشد. scan بعدی20 خطای handler روی workspace غایب آشکار کرد؛ نصب handler به وجود workspace وابسته و scan560 دوباره بدون خطا شد. draft در گذار denied/unknown با capture لیست خالی از دست می‌رفت؛ اصلاح و سناریوی حفظ draft پاس شد. دکمه صرفاً موبایل در دسکتاپ no-op بود؛ در دسکتاپ پنهان شد. این‌ها نقص prototype بودند و تغییر production code نیستند.

## کنتراست محاسبه‌شده
محاسبه sRGB relative luminance روی tokenها؛ نسبت رنگ foreground به سفید و bg #f4f6f8:

| token | روی سفید | روی bg |
|---|---|---|
| text #172536 |15.51|14.31|
| muted #526174 |6.32|5.84|
| action #2454b5 |6.98|6.44|
| danger #a92d39 |6.73|6.21|
| success #126654 |6.88|6.35|
| warning #805200 |6.72|6.20|
| primary #3568d4 |5.14|4.75|

متن اصلی این ترکیب‌ها از4.5:1 بیشتر است؛ این بررسی انطباق کامل WCAG نیست. border/disabled/browser-native control/نقشه و انتخاب رنگ دلخواه باید در UI نهایی جدا بررسی شوند.

## شواهد تصویری
- evidence/redesign-map-desktop.png
- evidence/redesign-map-mobile.png و redesign-touch.png
- evidence/redesign-analysis-error.png
- evidence/redesign-data-empty.png
- evidence/redesign-data-loading.png

فایل‌های موقت CLI در `.playwright-cli/` و screenshotهای اولیه output/playwright برای بازتولید محلی هستند؛ نسخه شواهد اصلی در پوشه evidence همین گزارش قرار دارد. هیچ فایل حساس/توکن در تصویر یا fixture نیست.

## بازبینی نهایی ۲۰۲۶-۱۲-۱۵
پس از آخرین patch ابزار صرفاً موبایل، scan560 دوباره روی فایل نهایی اجرا شد: overflows=[]، pageErrors=[]؛ mobileToolsHidden در دسکتاپ true. تصویر دسکتاپ evidence/redesign-map-desktop.png از همین نسخه جایگزین شد. هش SHA256 prototype: `d66d77af95c4b760cf850bfca7820d3dce243be9e09fd56cd63cb4c842353c99`؛ tokens.css: `8f5b373ba7b06c839fe4cff53b7a21b9f5b3e5770e08ebad92277890595b020e`. سرور preview محلی فقط فایل‌های طراحی را روی127.0.0.1:4180 سرو می‌کند؛ سرویس محصول نیست.
