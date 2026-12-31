# Spec: حساب، ترجیحات و قابلیت‌ها

**Created**: 2026-12-14
**Status**: draft — تکمیل بررسی Gate 1؛ تأیید طراحی کاربر در انتظار
**Author**: تیم پروژه / Codex
**Epic**: frontend-redesign-2026-12-14

## مسئله
کاربر باید حساب و خروج را پیدا کند و فقط تنظیمات مؤثر و قابلیت مجاز را ببیند.

## هدف
اجرای مسیر مربوط با API واقعی، حالات صادقانه، رابط انگلیسی/LTR و عدم پسرفت profile مستقل؛ پذیرش فقط با شواهد آزمون همین مرحله.

## داستان کاربر
- به‌عنوان کاربر hosted، به Account/Security/Usage/Connections می‌روم و Sign out واقعی دارم.
- به‌عنوان مدیر self-hosted، امکانات مجاز plugin/config/weights قبلی را در بخش تخصصی حفظ می‌کنم.

## الزام‌های ضروری
- Account action/URL معتبر محلی از host؛ registration unknown بدون Create account؛ invite/request/self-service مطابق policy
- طراحی هماهنگ هویت sign-in/recovery/verify/expired؛ اجرای واقعی با Keycloak میزبان
- Preferences مؤثر: panel layout و display preferences؛ ذخیره فقط غیرحساس و scoped؛ هیچ token/query/file/geometry در localStorage
- Capabilities خواندنی hosted با allowed/denied/unknown reason و readiness معتبر؛ health جانشین provider readiness نیست
- Diagnostics و plugin/runtime administration جدا و تابع permission؛ self-hosted features معتبر حفظ
- Personal token/MCP مسیر تخصصی link میزبان؛ secrets/password در هسته دریافت نشود

## مطلوب پس از الزام‌ها
پرداخت بصری بیشتر یا بهینه‌سازی فقط پس از عبور رفتارهای پذیرش؛ هیچ صفحه اصلی یا سناریوی خطا اختیاری نیست.

## خارج دامنه
ساخت هویت/صف/ACL جدید در هسته، تغییر فایل S3Geo، فعال‌سازی عضویت عمومی، انتشار عمومی و deploy تولید. بازنویسی نامرتبط pipeline و مهاجرت framework مجاز نیست.

## داده و API
host bootstrap فعلی صرفاً baseUrl/getHeaders/onAuthError/policy/downloadSink دارد؛ account/session/membership extension پیشنهادی و linkها از میزبان می‌آیند؛ هیچ API هویتی خیالی فراخوانی نشود.
جدول یا migration دیتابیس جدید در این مرحله تعریف نمی‌شود. Domain شناسه project/data/run را نگه می‌دارد؛ اعتبار هویت و مالکیت فقط از سرور می‌آید.

## UI
صفحه‌ها و states این feature در `.planning/design/screens/workbench-v2/` طراحی می‌شوند؛ UI انگلیسی، ریشه lang=en/dir=ltr؛ داده فارسی در محدوده مستقل حفظ می‌شود.

## لبه‌ها و معیار آزمون
- sign-out → clear scope/poll stop؛ account switch → عدم افشای state قبلی
- unknown registration → CTA ساخت حساب ندارد
- denied config → mutation غیرقابل ارسال و سرور همچنان enforce
- preference reload → مقدار مؤثر؛ data حساس در storage نیست

## وابستگی‌ها
Featureهای مقدم: 01. ماتریس API و شرح کار میزبان: `docs/redesign-2026-12-14/contract-matrix.fa.md` و `host-dependencies.fa.md`.

## روش پذیرش
TDD رفتار جدید: ثبت Red واقعی → حداقل Green → refactor؛ contract fixture مشخص با staging/live یکی نیست. Design Gate پیش از production code؛ Gate3.5 و security review در مرحله مالک تغییر.

## Gate 1
- [x] مسئله و هدف مشخص؛ داستان کاربر؛ must/nice/out روشن.
- [x] قرارداد موجود از پیشنهادی جدا؛ migration داده جدید تعریف نشده.
- [x] حداقل سه حالت لبه و آزمون موفق/خطا؛ وابستگی و مالک روشن.
- [ ] تأیید طراحی concrete توسط کاربر و برنامه مشتق‌شده پیش از build.

ردیابی ممیزی: UX-05،21،22،23،27.
