# راهنمای اپراتور هوشمندی مکانی

## وضعیت این تحویل

این سند وضعیت M6 را گزارش می‌کند؛ تا وقتی gate نهایی M6 بسته نشده، release آمادهٔ استقرار نیست. قابلیت‌های network، raster و API/MCP در M5 پیاده شده‌اند. تصمیم خودکار Jev فقط با پروفایل کالیبراسیون پذیرفته‌شده، scope منطبق و hard checks فعال می‌شود؛ در غیر این صورت سامانه باید abstain یا سؤال کند.

مرجع API عمومی importهای کتابخانه [S3Geo](../../S3GEO_PUBLIC_API.md) است؛ وضعیت هر محیط و release target در [ماتریس پذیرش میزبان](host-acceptance-matrix.fa.md) ثبت می‌شود.

## پیکربندی امن

- متغیرهای Jev در `.env` محلی: `JEV_API_ENDPOINT`، `JEV_ALLOWED_HOSTS`، `JEV_API_KEY`، `JEV_MODEL` و `JEV_TIMEOUT_SECONDS`.
- پیکربندی فعلی Jev از FarsiRouter استفاده می‌کند: `JEV_API_ENDPOINT=https://api.farsirouter.ir/v1/decisions` و `JEV_MODEL=jev-1.14` با قالب بومی JEV.
- `JEV_ALLOWED_HOSTS=api.farsirouter.ir` باید hostname دقیق باشد؛ مقصد mismatch رد می‌شود. API key فارس‌روتر را در `JEV_API_KEY` محلی قرار دهید.
- کلید را در log، manifest، گزارش، test fixture یا commit قرار ندهید. کلید افشاشده را rotate کنید.
- سقف تأییدشدهٔ فعلی برای آزمون‌ها ۱ دلار است؛ پیش از اجرای benchmark باید runner این سقف را enforce کند و بعد از رسیدن به آن تماس جدیدی نفرستد. پیاده‌سازی و شواهد این enforcement هنوز در E05 باز است.

## rollout و توقف

1. ابتدا اجرای shadow و ثبت evidence بدون اقدام عملیاتی جدید.
2. پس از تأیید holdout و readiness، feature flag را برای scope محدود روشن کنید.
3. kill switch: `adaptive_enabled=false` در تنظیم میزبان؛ runهای جاری را طبق سیاست cancel/reconcile مدیریت کنید.
4. rollback: خاموش‌کردن flag، بازگرداندن artifact/version قبلی و بررسی runهای نامعلوم؛ export مبهم را replay نکنید.

## محدودیت‌های فعال

در M6 تا زمان تکمیل benchmark واقعی، آزمون خرابی، نصب wheel خارج checkout و بازبینی gate، وضعیت release باید `not_ready` بماند. گزارش M6 منبع حقیقت وضعیت است.
