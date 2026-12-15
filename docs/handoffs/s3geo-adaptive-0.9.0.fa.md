# تحویل نسخهٔ 0.9.0 به سیشن S3Geo

## پیام آماده برای انتقال

«برای پروژهٔ smart_spatial_system نسخهٔ 0.9.0 را استفاده کن. قابلیت جدید orchestration تطبیقی opt-in است: هدف ثابت، ارزیابی نتیجهٔ هر مرحله، اصلاح محدود پلن، checkpoint پایدار و coverage الزام‌ها. پس از تأیید وجود نسخه روی PyPI، آن را با `python -m pip install --upgrade smart-spatial-system==0.9.0` نصب و نسخه را بررسی کن. برای فعال‌سازی، `create_adaptive_service` را روی OrchestratorService خصوصی موجود بساز و `s3geo.analyze` یا API اختیاری `/analysis-runs` را متصل کن. ارتقای بسته، `/query` و UI قبلی را خودکار تطبیقی نمی‌کند. راهنمای اتصال و آزمون پذیرش در همین سند و docs/ADAPTIVE_RUNS.md است.»

## هویت بسته و نصب

مسیر پیشنهادی برای نسخهٔ منتشرشده: `python -m pip install --upgrade smart-spatial-system==0.9.0`. وجود نسخه را در [PyPI](https://pypi.org/project/smart-spatial-system/0.9.0/) و [Release](https://github.com/arazshah/smart_spatial_system/releases/tag/v0.9.0) بررسی کنید. اطلاعات زیر مسیر جایگزین برای wheel محلی آزمایش‌شده است.

- مخزن: `/home/araz/Projects/Career/smart_spatial_system`
- شاخه: `codex/adaptive-spatial-orchestration`
- مبنای توسعه: `f76faf9`؛ مرجع نهایی انتشار tag `v0.9.0` است. checksum محلی ثبت‌شده مربوط به build آزمایشی پیش از commit است؛ فایل PyPI و GitHub Actions ممکن است checksum متفاوت داشته باشد.
- wheel: `/home/araz/Projects/Career/smart_spatial_system/dist/smart_spatial_system-0.9.0-py3-none-any.whl`
- source archive: `/home/araz/Projects/Career/smart_spatial_system/dist/smart_spatial_system-0.9.0.tar.gz`
- checksum نهایی و نتیجهٔ verification در `docs/handoffs/adaptive-0.9.0-verification.fa.md` ثبت شده است.

در محیط Python بک‌اند S3Geo، پس از انتخاب venv درست:

```bash
python -m pip install /home/araz/Projects/Career/smart_spatial_system/dist/smart_spatial_system-0.9.0-py3-none-any.whl
python -c 'from importlib.metadata import version; from s3geo import analyze; print(version("smart-spatial-system"))'
```

خروجی نسخه باید 0.9.0 باشد. اگر پروژهٔ میزبان dependency lock دارد، آن را با همین artifact تطبیق دهد؛ editable checkout قدیمی و wheel جدید را مخلوط نکند. در ماشین دیگر، wheel را منتقل و SHA-256 را مقایسه کند. wheel فقط کد Python جدید را می‌رساند؛ frontend بازطراحی‌شدهٔ دیگری از workspace همراه آن تحویل نمی‌شود.

## قرارداد اتصال میزبان

۱. runtime خصوصی context موجود را نگه دار؛ از `smart_spatial_system.adaptive.bootstrap.create_adaptive_service(orchestrator, context_id=trusted_id, policy=...)` استفاده کن. context_id باید نتیجهٔ هویت و مجوز سمت سرور باشد. هر instance API به همان context متصل است؛ این patch خودبه‌خود multi-tenant router نمی‌سازد.
۲. مسیر کتابخانه: `s3geo.analyze(adaptive, query, inputs)`؛ نتیجه `run/result/step_limit_reached` است. حالت waiting_for_input را در UI به پرسش قابل پاسخ تبدیل کن.
۳. مسیر HTTP: در `api.main.create_app` پارامترهای `adaptive_service` و `adaptive_access_dependency` را بده. dependency احراز هویت/مجوز موجود باید `request.state.adaptive_context_id` را تنظیم کند و action hints جدید execute/read/respond/cancel را در policy میزبان لحاظ کند. این dependency جای auth موجود را نمی‌گیرد.
۴. ورودی نام‌دار FeatureCollection یا upload_ref خصوصی است. source_ref به resolver اختصاصی دارای ACL نیاز دارد. secret، URL یا مسیر دلخواه کاربر را به‌عنوان reference معتبر نپذیر.
۵. خروجی را از result و artifact IDهای منتشرشده بخوان؛ فایل private store را مستقیم expose نکن. مسیر دانلود نسبی، auth و base path gateway را حفظ کند. نتیجهٔ partial با هشدار و coverage نمایش داده شود.
۶. SQLite و artifacts زیر runtime/adaptive را در backup و retention قرار بده. dispatcher از lifespan app استفاده می‌کند. یک سرویس context پایدار نگه دار؛ دو نسخهٔ برنامه روی یک runtime خصوصی همزمان اجرا نشوند.
۷. بودجه و deadline و سقف storage را میزبان تنظیم کند. سقف concurrency این نسخه فقط invocationهای adaptive است؛ ظرفیت کل legacy+adaptive در میزبان کنترل شود.

## قابلیت دقیق و محدودیت

- اجرای vector از همان Catalog/Registry/DeterministicPlanner/DagExecutor؛ موتور GIS جدید ندارد.
- ورودی snapshot‌شده، profile، provenance، ارزیابی پیش‌شرط/خروجی و عدم مصرف خروجی rejected.
- اصلاح پلن با revision، حفظ هدف/threshold/ورودی موضوع، invalidation descendants و حفظ خروجی مستقل.
- retry فقط transient ساختاریافته؛ probe تشخیصی محدود؛ ابهام و unknown به clarification/blocked منجر می‌شود.
- queue پایدار، idempotency، event cursor، cancellation، result و دانلود accepted؛ restart خروجی commit‌شده را دوباره اجرا نمی‌کند.
- مدل برنامه‌ریز و تصمیم‌گیر تزریقی و جدا؛ Jev adapter موجود است ولی بدون calibration واقعی advisory می‌ماند. هیچ تست پولی واقعی اجرا نشده است.
- مسیر بدون مدل فقط فیلتر عددی صریح و nearest دو لایه؛ فهم عمومی و مرکب زبان تضمین نشده. برای عملیات پیچیده، planner سازگار یا QuerySpec برنامه‌ای معتبر لازم است.
- raster adaptive، write/SQL آزاد، UI جدید و قطع فوری plugin مسدودکننده پیاده نشده‌اند. این‌ها به‌عنوان قابلیت حاضر معرفی نشوند.

## آزمون پذیرش در S3Geo

| سناریو | انتظار |
|---|---|
| مسیر قبلی query | همچنان با قرارداد موجود کار کند |
| FeatureCollection با valueهای ۵ و ۲۰، درخواست `sites value > 10` | succeeded، تنها عارضهٔ ۲۰، coverage معتبر و artifact قابل دانلود |
| درخواست مبهم | waiting_for_input؛ پاسخ با expected_revision فعلی و سپس ادامه |
| درخواست دوشرطی در مسیر ساده | clarification یا planner صریح؛ شرط دوم بی‌صدا حذف نشود |
| nearest با CRS نامعلوم | عدم موفقیت کاذب؛ precondition/clarification |
| scope/مالک دیگر و artifact حدسی | دسترسی رد شود |
| تکرار idempotency key با payload یکسان/متفاوت | همان run / conflict |
| لغو قبل از مرحله بعد | اجرای مرحلهٔ جدید انجام نشود |
| restart با run ذخیره‌شده | خروجی commit‌شده دوباره اجرا نشود؛ attempt نامعلوم reconciliation بخواهد |
| تغییر config هنگام run فعال | API پاسخ 409؛ drift خارجی باعث blocked شود |
| مدل فاقد calibration | تصمیم advisory؛ hard check قابل دورزدن نباشد |

این تحویل به معنی فعال‌شدن روی S3Geo نیست؛ سیشن میزبان باید اتصال محلی، dependency policy و آزمون‌های بالا را روی runtime خودش انجام دهد. برای نصب روی میزبان واقعی، انتشار یا تغییر سرویس آن محیط باید در همان سیشن مجاز باشد.
