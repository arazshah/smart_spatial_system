# بازبینی جامع وضعیت M6 و facade کتابخانهٔ S3Geo

تاریخ بازبینی: ۲۰۲۶-۱۲-۲۰
وضعیت: **M6 هنوز gate نشده است.** این سند گزارش بازبینی و شکاف‌هاست؛ پذیرش نهایی انتشار نیست.

## شواهد جدید Jev

- مدل `jev-1.14` در FarsiRouter از `POST /v1/decisions` و قالب JEV بومی استفاده می‌کند.
- تست Chabokan نشان داد Jev در فهرست مدل‌ها دیده می‌شود، اما `chat/completions` و `responses` آن را با `unsupported_endpoint_for_model` رد می‌کنند؛ routeهای System One آزموده‌شده هم `404` بودند.
- endpoint در `.env` به `https://api.farsirouter.ir/v1/decisions` تغییر یافت؛ hostname allowlist برابر `api.farsirouter.ir` است و کلید فقط در `.env` محلی قرار دارد.
- تست واقعی از factory و adapter پروژه پاسخ معتبر گرفت: status=`ok`، انتخاب=`ABSTAIN`، توزیع احتمال معتبر، usage برابر ۳۷۲ توکن ورودی و ۳۷ خروجی.
- FarsiRouter شناسهٔ مدل نسخه‌دار TypeSafe برمی‌گرداند. matcher فقط alias تنظیم‌شده یا `typesafe/<alias>-YYYYMMDD` را می‌پذیرد.
- قیمت صفحهٔ مدل: ۰٫۰۳۱ دلار به‌ازای یک میلیون توکن ورودی و خروجی بدون هزینه؛ هزینهٔ تخمینی درخواست حدود ۰٫۰۰۰۰۱۱۵۳۲ دلار. این یک smoke test است، نه benchmark کیفیت.
- regression provider، کل suite و Ruff سبز شدند: **۳۰۰۶ passed، ۹ skipped، ۱۰ warning**؛ `ruff check .` و `git diff --check` سبز.
- wheel تازه بیرون checkout ساخته و از مسیر نصب موقت import شد؛ SHA-256: `8c79e19246b59050148a626b2f55231e682cd48c8c51f9ee96a4b5e5f042c04e`.

## بررسی `s3geo`

کاربر می‌خواهد با `import s3geo` به سطح استفادهٔ بک‌اند دسترسی ساده داشته باشد. این الزام اکنون به E07 افزوده و پیاده‌سازی شده است:

- facade اکنون ۲۵۶ نام عمومی را در ریشه دارد: orchestration/planning از `__all__` منبع، adaptive/storage curated API، validationهای شبکه/رستر، replay/worker/effects/provider و release verification. ۱۴۳ export adaptive در namespace lazy هستند.
- `s3geo/adaptive` و `s3geo/storage` export mapهای lazy دارند تا `import s3geo` بارگذاری ناخواستهٔ dependencyهای پلتفرمی را تحمیل نکند.
- pluginهای پویا عمداً flat-export نمی‌شوند و با registry resolve می‌شوند.
- مشخصات، راهنمای API، integration guide و آزمون‌ها برای identity، `__all__`، star import، dotted import، namespaceها و import laziness اضافه شدند. آزمون‌های exhaustive facade **۱۳ passed** هستند. wheel قبلی بیرون checkout نصب شد؛ wheel پس از گسترش نهایی exportها باید دوباره ساخته شود.

### تصمیم معماری اجراشده برای S3Geo

فهرست API پایدار در [مشخصات S3Geo](../../superpowers/specs/s3geo-public-api.fa.md) تعریف و facade در `s3geo/` پیاده‌سازی شده است. این نیاز اکنون بخشی از E07 است و بسته‌شدن آن منوط به suite کامل، wheel بیرون checkout و بررسی نهایی است.

## کارهای باقی‌ماندهٔ gate M6

1. **E05:** دو زبان واقعاً از provider اجرا شدند و cap هزینه پاس ماند؛ اما tuning فقط fa=۸/en=۱۲ و holdout fa=۱۶/en=۲۴ دارد. false acceptance انگلیسی در holdout و تکرار آن صفر نیست؛ profile admissible وجود ندارد. E05 هنوز holdout مستقل کافی و نتیجهٔ بی‌خطای false acceptance لازم دارد.
2. **E06:** fault component campaign و benchmark GIS ۲۰-context در حال تکمیل‌اند. این‌ها plugin-level و local هستند؛ host API/worker/object-store end-to-end هنوز اجرا نشده است.
3. **E07:** S3Geo API و مدارک میزبان‌مستقل آماده شده‌اند. host واقعی، پذیرش flag/kill switch، rollback، و attestation مورداعتماد به staging/production وابسته‌اند.
4. **اتصال evidence به release:** شواهد فعلی محلی و working tree تغییرکرده است؛ به revision یک release candidate متعهد و attestation مورداعتماد وصل نشده است.

نتیجه: S3Geo facade و آزمون‌های محلی گسترش یافته‌اند، budget cap فعال است و benchmark واقعی کیفیت را کافی نشان نداده است. هیچ آمادگی انتشار یا auto-act ادعا نمی‌شود. بازبینی این نوبت خودبازبینی است؛ جای بازبینی مستقل نهایی E07 را نمی‌گیرد.
