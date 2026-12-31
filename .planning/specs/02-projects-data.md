# Spec: پروژه‌ها و چرخه داده

**Created**: 2026-12-14
**Status**: draft — تکمیل بررسی Gate 1؛ تأیید طراحی کاربر در انتظار
**Author**: تیم پروژه / Codex
**Epic**: frontend-redesign-2026-12-14

## مسئله
فرم‌های ممنوع و وضعیت upload مبهم، کاربر را به مسیر نامعتبر می‌فرستند؛ پروژه و داده باید زمینه معتبر تحلیل باشند.

## هدف
اجرای مسیر مربوط با API واقعی، حالات صادقانه، رابط انگلیسی/LTR و عدم پسرفت profile مستقل؛ پذیرش فقط با شواهد آزمون همین مرحله.

## داستان کاربر
- به‌عنوان تحلیلگر، پروژه می‌سازم، داده مجاز اضافه و metadata آن را بررسی می‌کنم تا ورودی آماده را صریحاً انتخاب کنم.

## الزام‌های ضروری
- Projects با جست‌وجو/مرتب‌سازی روی محدوده واقعی دریافت‌شده؛ سقف/صفحه با label روشن
- Create project شامل نام/توضیح؛ rename/archive/delete تنها با endpoint معتبر و semantics مستند
- Data با جست‌وجو، نوع، CRS/size/time/count معتبر یا Not available؛ هیچ صفر حدسی
- Add data مسیر فایل پیش‌فرض؛ upload/validation/processing/ready جدا؛ درصد فقط با اندازه‌گیری
- allowlist/limit از profile؛ ZIP shapefile صحیح، CSV قرارداد مختصات و CRS، raster tif/tiff مجزا
- Inspect با vector map/attribute sample و sample/total مجزا؛ raster metadata جدا از imagery
- اتصال PostGIS/WFS/WMS/URL/CSV فقط با قابلیت مجاز؛ self-hosted فعلی حفظ؛ password/SQL مسیر پیش‌فرض نیست
- تعویض پروژه و پاسخ دیررس با request scope token؛ داده/نتیجه قبلی به پروژه تازه نسبت داده نشود

## مطلوب پس از الزام‌ها
پرداخت بصری بیشتر یا بهینه‌سازی فقط پس از عبور رفتارهای پذیرش؛ هیچ صفحه اصلی یا سناریوی خطا اختیاری نیست.

## خارج دامنه
ساخت هویت/صف/ACL جدید در هسته، تغییر فایل S3Geo، فعال‌سازی عضویت عمومی، انتشار عمومی و deploy تولید. بازنویسی نامرتبط pipeline و مهاجرت framework مجاز نیست.

## داده و API
GET/POST /projects، GET /projects/{id}، GET /projects/{id}/data-sources، POST /uploads/vector|raster، GET/PATCH/DELETE /data-sources/{id} و GET preview موجودند؛ قابلیت hosted و صفحه‌بندی نیازمند projection دقیق‌اند.
جدول یا migration دیتابیس جدید در این مرحله تعریف نمی‌شود. Domain شناسه project/data/run را نگه می‌دارد؛ اعتبار هویت و مالکیت فقط از سرور می‌آید.

## UI
صفحه‌ها و states این feature در `.planning/design/screens/workbench-v2/` طراحی می‌شوند؛ UI انگلیسی، ریشه lang=en/dir=ltr؛ داده فارسی در محدوده مستقل حفظ می‌شود.

## لبه‌ها و معیار آزمون
- فرمت نامعتبر/ZIP ناقص/422/413/quota → فرم قابل‌بازیابی، ready جعلی ممنوع
- پروژه خالی و پاسخ دیررس قبلی → عدم نمایش داده بیگانه
- raster بدون bounds/CRS → metadata only؛ vector sample حداکثر واقعی
- فیلتر روی فهرست محدود → برچسب همین فهرست، نه جست‌وجوی سراسری

## وابستگی‌ها
Featureهای مقدم: 01. ماتریس API و شرح کار میزبان: `docs/redesign-2026-12-14/contract-matrix.fa.md` و `host-dependencies.fa.md`.

## روش پذیرش
TDD رفتار جدید: ثبت Red واقعی → حداقل Green → refactor؛ contract fixture مشخص با staging/live یکی نیست. Design Gate پیش از production code؛ Gate3.5 و security review در مرحله مالک تغییر.

## Gate 1
- [x] مسئله و هدف مشخص؛ داستان کاربر؛ must/nice/out روشن.
- [x] قرارداد موجود از پیشنهادی جدا؛ migration داده جدید تعریف نشده.
- [x] حداقل سه حالت لبه و آزمون موفق/خطا؛ وابستگی و مالک روشن.
- [ ] تأیید طراحی concrete توسط کاربر و برنامه مشتق‌شده پیش از build.

ردیابی ممیزی: UX-05،13،14،15،24،27.
