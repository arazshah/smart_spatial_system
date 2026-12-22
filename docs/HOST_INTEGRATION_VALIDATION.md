# گزارش اعتبارسنجی اتصال میزبان 0.8.0

تاریخ: ۲۰۲۶-۱۲-۱۲. قرارداد: **1.0.0**. مبنا: `302759b052032b92ba1db69ed7941cf132a69b1c` / 0.7.0. فقط ریپوی هسته تغییر کرده است؛ ریپوی خارجی S3Geo و استقرار زنده آن بررسی یا تغییر نکردند.

## محیط و نتایج واقعی محلی

Python 3.12.3؛ Node 24.20.0؛ npm 9.2؛ Chromium Playwright. ابتدا venv جدا ساخته شد و `pip install -e '.[dev,postgis,raster,pdf,mcp,h3]' build` تکمیل شد. اجرای زودهنگام هم‌زمان با نصب، خطای collection داشت؛ **Red محسوب نشد**. baseline واقعی بعد از نصب: **2666 passed, 2 skipped, 9 warnings**.

| فرمان / دامنه | نتیجه نهایی |
|---|---|
| `python -m pytest -q`، full extras | **2688 passed, 2 skipped, 9 warnings**؛ 62.71s |
| `ruff check .` | موفق، بدون خطا |
| `cd frontend && npm test` | **62 passed / 7 files** |
| `npm run lint` | صفر خطا؛ ۵ هشدار قدیمی dependency hook در React |
| `npm run test:e2e` | **4 passed**؛ query 401 و secondary outputs 403، دسکتاپ و موبایل |
| `npm run build` و `npm audit` | موفق؛ **0 vulnerabilities**؛ هشدار dynamic/static import موجود |
| frontend کپی‌شده خارج checkout، بدون node_modules/dist؛ `npm ci && npm test && npm run build` | موفق؛ 62 آزمون و build کامل |
| `python -m build` | wheel و sdist 0.8.0 ساخته شدند |
| نصب wheel در venv جدا، اجرای `scripts/verify_host_release.py` از `/tmp` | موفق؛ import نصب‌شده، auth، project، upload/preview، config پکیج، query و restart history |
| بسته‌بندی candidate و اجرای `verify_frontend_archive.mjs` روی dist استخراج‌شده | موفق در دسکتاپ و موبایل؛ candidate پیش از commit دارای `dirty=true` است و انتشار نهایی محسوب نمی‌شود |
| بازبینی مستقل امنیت | APPROVED؛ 53 frontend و 19 backend آزمون مستقل موفق؛ بدون blocker |
| بازبینی مستقل Gate 3.5 | ACCEPT؛ 10 backend و 6 frontend آزمون مستقل موفق؛ بدون blocker |

دو skip مربوط به تست‌های موجود و وابستگی/شرایط اختیاری‌اند؛ موفقیت اتصال زنده PostGIS یا مدل خارجی از این گزارش نتیجه نمی‌شود. warningهای backend مربوط به rasterio و georeference fixtureها هستند.

## شواهد Red → Green

- transport/client: ۳۸ شکست assertion واقعی پیش از اصلاح؛ همه wrapperهای JSON، config و FormData به نشست مشترک منتقل شدند. download: ۸ شکست واقعی؛ binary sink، سقف حافظه حتی بدون Content-Length، auth و URL غیرمجاز سبز شدند. build guard کلید: یک شکست واقعی سپس سبز؛ مقدار secret چاپ نمی‌شود.
- policy/auth: دو شکست واقعی؛ redaction config چهار شکست واقعی. یافته‌های smoke/status diagnostics، runtime alias، intent غیرصریح مدل و connector preview ابتدا با regression قرمز بازتولید، سپس رفع شدند. آزمون همه operationهای غیرعمومی از OpenAPI استخراج می‌شود و روی lazy router شمارش صوری ندارد. mount و root_path نیز پوشش داده شدند.
- persistence/isolation: نبود history_path ابتدا قرمز؛ دو process هم‌زمان با شناسه رکورد یکسان و داده متفاوت، سپس restart واقعی هر دو، موفق شدند. uploads/projects/outputs/history/plugin config/state/weights/feedback/report/export/cache بررسی شدند؛ محیط parent دست‌نخورده ماند. تست‌های concurrent write و corrupt history نیز موفق‌اند. spy مربوط به dotenv ابتدا قرمز سپس سبز شد.
- UI: download link، config policy، English copy و نمایش plugins هنگام منع runtime ابتدا قرمز سپس سبز شدند. مرورگر انقضای query و secondary outputs را با cookie HttpOnly و CSRF بررسی می‌کند؛ پیش‌نویس و نتیجه قبلی حفظ می‌شوند. دانلود باینری واقعی با bytes `[0,255,1,128]` بررسی شد. آزمون موبایل ابتدا به‌علت پوشیده‌شدن inspector زیر ابزار ثابت شکست خورد؛ پس از اصلاح محدود CSS، هر چهار سناریو موفق شدند.
- binary backend: دانلود **8 MiB** با SHA-256، range 206/416، auth، 404 و traversal؛ preview برداری **12000 feature** با نمونه 100 و hash دانلود کامل. این‌ها characterization رفتار موجودند، نه ادعای Red برای قابلیت موجود.
- release: mismatch نسخه/commit، dirty source، symlink فرزند و root، checksum و manifest آزموده‌اند. symlink root ابتدا شکست امنیتی واقعی داشت و رفع شد. اعتبارسنجی runtime base ابتدا قرمز سپس سبز؛ guardهای build برای URL credential/protocol-relative/backslash نیز موفق‌اند.

لاگ اجرای محلی در فایل‌های log موقت محلی ذخیره شده است؛ این مسیرها artifact پایدار نیستند. CI همان فرمان‌ها را روی commit PR اجرا می‌کند و workflow انتشار دوباره آزمون، نصب wheel، archive و checksum را پیش از انتشار الزام می‌کند.

## دامنه و محدودیت‌ها

تمام پنل‌ها و componentهای موجود در inventory قرارداد ثبت شده‌اند؛ پنج ورودی ابزار اصلی در مرورگر حفظ شده‌اند. آزمون browser یک gateway محلی mock است؛ همه تحلیل‌های مکانی یا تمام فرم‌های پنل‌ها را با سرویس خارجی زنده اجرا نمی‌کند. پوشش endpointها و قابلیت‌های قدیمی از suite backend و ماتریس قرارداد می‌آید. HTML تولیدشده فقط دانلود octet-stream است و preview فعال HTML اضافه نشده است.

worker مستقل مرز مالکیت state است، **sandbox امنیتی OS نیست**؛ filesystem permissions، شبکه، resource limit، هویت و gateway مسئولیت میزبانند. service مشترک tenant-safe معرفی نمی‌شود. چند writer روی directory مشترک پشتیبانی نمی‌شود. upload/preview JSON فعلاً memory-bound هستند؛ Blob fallback سقف 64 MiB دارد؛ فایل بزرگ‌تر نیازمند sink میزبان است. progress فعلی polling است؛ cancellation اجرای سرور و resumable client اضافه نشده‌اند.

config عمومی فقط برای سه schema مجاز است؛ سایر pluginها metadata-only/server-managed باقی‌اند. history اختیاری پایدار می‌شود؛ collector/proposal زنده پس از restart بازسازی نمی‌شوند. اسرار خروجی/backup قدیمی خودکار پاک نمی‌شوند. OIDC، user DB، ACL، سهمیه تجاری، S3 و superadmin در این تغییر ساخته نشده‌اند.

نتیجه انتشار، commit نهایی و checksum archive نهایی باید از GitHub Release همان tag و manifest آن تأیید شوند؛ صرف وجود wheel یا این گزارش، اثبات انتشار موفق نیست. راهنمای [مهاجرت](MIGRATION_0_7_TO_0_8.md)، [integration](HOST_INTEGRATION.md)، [ماتریس](HOST_API_MATRIX.md) و [schemaها](HOST_API_SCHEMAS.md) بخشی از تحویل هستند.
