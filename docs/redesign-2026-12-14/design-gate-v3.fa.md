# گزارش نهایی Gate طراحی و کد — 0.10.1

تاریخ: 2026-12-31. رابط محصول انگلیسی و LTR است. طرح بصری از Cartographic Studio v2 تأییدشدهٔ کاربر پیروی می‌کند و workflowهای adaptive نسخهٔ 0.10.1 را به آن اضافه می‌کند.

## حکم‌ها

| Gate | حکم | دامنه |
|---|---|---|
| Design Gate | ACCEPT | tokenهای رنگ، چیدمان Results، navigation موبایل، access به تمام routeها، timeline رخدادها و capability-gating revision/preferences |
| Gate 3.5 | ACCEPT | freshness نتیجه، policyهای عملیات adaptive، تاریخچهٔ scoped، CRS دقیق و event cursor |
| Security review | APPROVED upstream | projection دادهٔ run، artifact path و حفظ اسرار؛ provider و authorization میزبان جداگانه باید آزموده شوند |

## اصلاح‌های بازبینی

- Results به outcome، تب‌های Summary/Table/Files، پوشش نیازها و محصولات پذیرفته‌شده در دو ستون responsive تقسیم شد.
- mobile More دسترسی به Results و History می‌دهد؛ Account از header در دسترس است.
- timeline از وجود result نهایی مستقل است و هرگاه event projection معتبر موجود باشد دیده می‌شود.
- palette در `tokens.css` تعریف شده و CSS فرانت از tokenها استفاده می‌کند.
- adaptive فقط با capability و policyهای دقیق true برای read/execute/export/respond فعال می‌شود؛ cancel policy جدا دارد.
- نتیجهٔ قدیمی هنگام آغاز تحلیل تطبیقی پاک می‌شود؛ map فقط CRSهای دقیق EPSG:4326 را می‌پذیرد.
- history account-wide به‌عنوان history پروژه استفاده نمی‌شود؛ callback scoped میزبان لازم است.

## محدودیت‌های وضعیت امنیت

این حکم به معنی فعال‌شدن hosted روی S3Geo نیست. Bootstrap فعلی reactive session provider ندارد؛ میزبان باید CSRF را ارسال و enforce کند، actionها را سرور authorize کند، revocation و account change را مدیریت کند و `listHistory` را با owner/project scope و cursor پایدار متصل کند. frontend policy صرفاً راهنمای نمایش کنترل‌هاست.
