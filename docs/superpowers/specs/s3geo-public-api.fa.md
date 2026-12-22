# مشخصات API عمومی S3Geo

## هدف

کاربر با `import s3geo` به سطح عمومی و پشتیبانی‌شدهٔ بک‌اند دسترسی داشته باشد؛ بدون آن‌که مسیرهای داخلی پراکنده را حفظ کند. مسیرهای قدیمی `s3geo.query()`، `s3geo.registry()` و `s3geo.analyze()` سازگار بمانند.

## قرارداد عمومی

- ریشهٔ `s3geo` همهٔ نام‌های پایدار از `orchestrator.__all__` و `orchestrator.planning.__all__` را با همان object identity در دسترس می‌گذارد؛ namespaceهای orchestration و planning هم dotted import پایتونی دارند.
- API تطبیقی در `s3geo.adaptive` و storage در `s3geo.storage` namespaceهای نام‌دار دارند؛ typeها و entry pointهای عمومی پرتکرارشان از ریشه نیز re-export می‌شوند.
- دسترسی pluginها با `s3geo.registry()` و resolve کردن نام capability انجام می‌شود؛ همهٔ functionهای plugin به‌صورت flat در ریشه صادر نمی‌شوند چون registry پویا است و نام‌ها/وابستگی‌های اختیاری آن متغیرند.
- فقط API عمومی نام‌گذاری‌شده صادر می‌شود. نمادهای private با پیشوند `_` یا helperهای داخلی facade محسوب نمی‌شوند.
- `__all__` تنها فهرست رسمی wildcard import است؛ هر attribute عمومی که از ریشه قابل‌دسترسی است باید در آن باشد.
- import سطح package نباید شبکه بزند، کلید بخواند یا provider را بسازد. وابستگی اختیاری GIS/PostgreSQL هنگام استفادهٔ واقعی باقی می‌ماند.

## معیار پذیرش

1. `import s3geo` و `from s3geo import <public name>` برای تمام exportهای اعلام‌شده موفق شوند.
2. identity هر re-export با source object برابر باشد؛ wrapper موازی یا class کپی ساخته نشود.
3. namespaceهای `s3geo.orchestrator`, `s3geo.planning`, `s3geo.adaptive` و `s3geo.storage` قابل‌استفاده باشند.
4. adaptive exports شامل API کاربرد، قراردادهای اصلی، provider، calibration، budget/authorization و storage adapterهای عمومی باشند.
5. plugin capabilityها با registry قابل‌resolve باشند و optional plugin failure رفتار tolerant موجود را حفظ کند.
6. آزمون wheel نصب‌شده بیرون checkout همان import/export contract را پاس کند.
7. مستندات برای user API، namespaceها، نمونهٔ import و مرزهای public/private به‌روز باشند.
