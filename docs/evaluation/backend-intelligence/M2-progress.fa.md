# گزارش نهایی فاز M2 — آگاهی داده و اعتبار روش

تاریخ اجرا و gate: ۲۰۲۶-۱۲-۱۹. **وضعیت: تکمیل؛ gate عبور کرد با محدودیت‌های صریح زیر.**

## دامنه و مبنا

- برنامهٔ اجرایی: [بستهٔ B — دانش داده و روش](../../superpowers/plans/backend-intelligence/b-data-methods.fa.md)
- مرجع الزام‌ها: [مشخصات جامع](../../superpowers/specs/2026-12-15-backend-spatial-intelligence-completion.fa.md) و [برنامهٔ مادر](../../superpowers/plans/2026-12-15-backend-spatial-intelligence-completion.fa.md)
- شاخه: `codex/backend-intelligence-m2`؛ مبنای کد M1: `38ff818`.
- تغییرهای قبلی frontend، packaging و فایل‌های جلسات دیگر خارج از دامنه ماندند و نباید با این گزارش/تغییرات M2 stage یا revert شوند.

## وضعیت اجرایی B01–B07

| Task | وضعیت | خروجی و شواهد |
|---|---|---|
| B01 — ارجاع نسخه‌دار داده | تکمیل | registry snapshot نسخه‌دار با hash و scope، batch reference، quota، قفل ثبت، کنترل symlink/permission و بررسی integrity؛ ورودی trusted source قابل‌جریان است. تست `test_dataset_references.py`. |
| B02 — پروفایل کیفیت | تکمیل | profile دقیق/نمونه‌ای، شمارش null و missing جدا، duplicate، extent، precision، CRS و هندسه؛ coverage بدون AOI برابر unknown است. تست `test_data_quality_profiles.py`. |
| B03 — تطبیق معنایی لایه و فیلد | تکمیل | binding مستقل لایه/فیلد و evidence برای واحد/enum/شناسه؛ ابهام و نبود شاهد به clarification/unknown می‌رسند، نه حدس. تست `test_semantic_data_binding.py`. |
| B04 — زمان و منشأ علمی | تکمیل | provenance محدود و پالایش‌شده، نسخه/تاریخ و policy جاری‌بودن؛ دادهٔ جاریِ لازم با زمان ناشناخته fail-closed می‌شود. تست `test_temporal_provenance.py`. |
| B05 — قرارداد روش و امکان‌سنجی | تکمیل | روش direct/geodesic/network/travel_time تفکیک شده؛ بررسی geometry/CRS/unit/extent و scale distortion؛ روش ناسازگار، ناموجود یا متعارض با هدف unknown/blocked است. تست `test_method_feasibility.py`. |
| B06 — آماده‌سازی کنترل‌شده | تکمیل | repair هندسه روی snapshot فرزند با lineage و حفظ نسخهٔ اصلی؛ افت بیش از policy نیازمند پذیرش است. تست `test_data_preparation_policy.py`. |
| B07 — مدل عدم قطعیت | تکمیل | ابعاد فهم/داده/روش/محاسبه جدا، missing دارای مخرج و شمار، عدم استفاده از confidence مدل به‌عنوان یقین علمی؛ uncertainty به ارزیابی و خروجی وصل است. تست `test_uncertainty_propagation.py`. |

## gate و شواهد نهایی

- آزمون‌های اختصاصی M2: **۴۵ passed**.
- Ruff: `.venv/bin/ruff check .` → **All checks passed**.
- کل مجموعه: `.venv/bin/python -m pytest -q` → **۲۸۹۷ passed, ۸ skipped, ۱۰ warnings in 320.51s**.
- هشدارها: ۱ هشدار deprecation در Starlette/httpx، ۷ هشدار pending deprecation دربارهٔ `rasterio.is_tiled` و ۲ هشدار `NotGeoreferenced` از تست‌های raster موجود؛ شکست آزمون نیستند و این تغییر M2 آن‌ها را ایجاد نکرده است.
- بازبینی مستقل correctness: آخرین یافتهٔ blocker دربارهٔ تعارض روش operation و goal رفع شد؛ reviewer اعلام کرد M2 آمادهٔ gate است.
- بازبینی امنیتی مستقل: **APPROVED؛ blocker باقی نمانده است.** قید ثبت‌شده: `schema_ref` و `provenance_ref` باید شناسهٔ تولیدشده توسط host/resolver باشند؛ هیچ‌کدام نباید secret یا ورودی خام باشند.

## محدودیت‌های اجرایی (اعلام‌شده، fail-closed)

1. مسیر `DatasetRef` جریانی در controller فقط برای `filter_features` مستقل پشتیبانی می‌شود: حداکثر ۲۵۶ batch، ۶۵٬۵۳۶ feature و ۶۴ MiB خروجی؛ sort سراسری، offset و عملیات دیگر fail-closed می‌شوند.
2. executor فعلی اجرای واقعی geodesic، network routing و travel-time ندارد. قرارداد امکان‌سنجی آن‌ها را قابل‌اجرا اعلام نمی‌کند؛ اتصال executor در دامنهٔ بعدی/پلاگین لازم است.
3. بدون AOI پوشش مکانی قابل‌محاسبه نیست و unknown گزارش می‌شود. برای داده‌های بزرگ‌تر از حد exact uncertainty داده نیز unknown باقی می‌ماند.
4. resolver قدیمی که کل FeatureCollection می‌دهد، ممکن است داده را در حافظه materialize کند؛ مسیر امنِ دادهٔ بزرگ باید `DatasetSource` batch iterator بدهد.
5. این gate به معنی تکمیل worker/queue، hosted storage، lifecycle/restore، budget/replay یا ادغام کامل network/raster نیست؛ آن‌ها در M4–M6 هستند.

## تصمیم gate

**M2 با محدودیت‌های بالا تکمیل و gate بسته شد.** معیار gate یعنی قراردادهای B01–B07 در کد به M1 وصل‌اند، unknownها به‌درستی حفظ می‌شوند، آزمون کامل و بازبینی‌های مستقل پاس‌اند. قابلیت‌هایی که executor یا زیرساخت لازم ندارند به‌عنوان فعال/دقیق ادعا نشده‌اند. مرحلهٔ بعدی طبق برنامهٔ مادر **M3 — چرخهٔ هوشمند کامل (C01–C06)** است.
