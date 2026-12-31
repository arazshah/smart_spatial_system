# Spec: نقشه، نتایج و تاریخچه

**Created**: 2026-12-14
**Status**: draft — تکمیل بررسی Gate 1؛ تأیید طراحی کاربر در انتظار
**Author**: تیم پروژه / Codex
**Epic**: frontend-redesign-2026-12-14

## مسئله
نقشه آماده کاذب، فایل با نوع غلط و تاریخچه fallback اعتماد به خروجی را از بین می‌برد.

## هدف
اجرای مسیر مربوط با API واقعی، حالات صادقانه، رابط انگلیسی/LTR و عدم پسرفت profile مستقل؛ پذیرش فقط با شواهد آزمون همین مرحله.

## داستان کاربر
- به‌عنوان تحلیلگر، نتیجه همان run را روی نقشه/جدول می‌بینم و فایل با نوع واقعی می‌گیرم.
- به‌عنوان کاربر چند پروژه، تاریخچه همان پروژه را باز می‌کنم و با لینک مستقیم برمی‌گردم.

## الزام‌های ضروری
- یک toolbar واقعی Layers/Basemap/Fit؛ input/output منشأ جدا؛ visibility/order/style/legend و selection map/table حفظ
- map states no-data/loading-data/ready/basemap-unavailable/layer-error/empty-result مستقل
- basemap hosted از config میزبان + attribution و CSP؛ error tile HTTP200 با تشخیص معتبر/diagnostics، نه ready تضمینی
- raster secure preview تنها با bounds/CRS معتبر؛ metadata به‌جای imagery جعل نشود
- Results Summary / Data / Files براساس خروجی واقعی؛ warnings و partial آشکار؛ Execution details/Raw پیشرفته
- جدول pagination/virtualization محلی نمونه با label scope؛ selection و دسترسی صفحه‌کلید
- فایل filename/MIME/size/status واقعی؛ streaming/auth/abort/memory cap حفظ؛ HTML download، بدون اجرای same-origin
- حذف matched.length ? matched : safeRequests؛ history فقط project binding معتبر یا فهرست global صریح
- history query/status/time/page با پشتیبانی سرور؛ timestamp/total/duration ناموجود ساخته نشود
- run URL و refresh و Back/Forward؛ Run again نسخه تازه با provenance؛ تضمین immutable فقط با پشتیبانی واقعی

## مطلوب پس از الزام‌ها
پرداخت بصری بیشتر یا بهینه‌سازی فقط پس از عبور رفتارهای پذیرش؛ هیچ صفحه اصلی یا سناریوی خطا اختیاری نیست.

## خارج دامنه
ساخت هویت/صف/ACL جدید در هسته، تغییر فایل S3Geo، فعال‌سازی عضویت عمومی، انتشار عمومی و deploy تولید. بازنویسی نامرتبط pipeline و مهاجرت framework مجاز نیست.

## داده و API
GET /requests و /requests/{id}/map-layers|outputs و مسیرهای artifact موجودند؛ hosted requests محدود فاقد project/time است. v1 jobs pagination دارد اما project filter/detail ندارد. DELETE job برابر cancel نیست.
جدول یا migration دیتابیس جدید در این مرحله تعریف نمی‌شود. Domain شناسه project/data/run را نگه می‌دارد؛ اعتبار هویت و مالکیت فقط از سرور می‌آید.

## UI
صفحه‌ها و states این feature در `.planning/design/screens/workbench-v2/` طراحی می‌شوند؛ UI انگلیسی، ریشه lang=en/dir=ltr؛ داده فارسی در محدوده مستقل حفظ می‌شود.

## لبه‌ها و معیار آزمون
- پروژه خالی + global requests → empty یا contract warning؛ هیچ fallback
- بازکردن run و تعویض سریع پروژه → پاسخ قدیمی اعمال نشود
- tileerror و tile دارای error با200 → unavailable/unknown و fallback مجاز
- PDF/HTML/CSV/raster filenames و browser handoff بدون completed ساختگی
- sample raster/vector، نتیجه خالی و text-only هرکدام حالت درست

## وابستگی‌ها
Featureهای مقدم: 01،02،03. ماتریس API و شرح کار میزبان: `docs/redesign-2026-12-14/contract-matrix.fa.md` و `host-dependencies.fa.md`.

## روش پذیرش
TDD رفتار جدید: ثبت Red واقعی → حداقل Green → refactor؛ contract fixture مشخص با staging/live یکی نیست. Design Gate پیش از production code؛ Gate3.5 و security review در مرحله مالک تغییر.

## Gate 1
- [x] مسئله و هدف مشخص؛ داستان کاربر؛ must/nice/out روشن.
- [x] قرارداد موجود از پیشنهادی جدا؛ migration داده جدید تعریف نشده.
- [x] حداقل سه حالت لبه و آزمون موفق/خطا؛ وابستگی و مالک روشن.
- [ ] تأیید طراحی concrete توسط کاربر و برنامه مشتق‌شده پیش از build.

ردیابی ممیزی: UX-03،04،08،18،19،20،28.
