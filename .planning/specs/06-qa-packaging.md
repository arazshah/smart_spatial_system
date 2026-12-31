# Spec: پذیرش، عملکرد و بسته‌بندی

**Created**: 2026-12-14
**Status**: draft — تکمیل بررسی Gate 1؛ تأیید طراحی کاربر در انتظار
**Author**: تیم پروژه / Codex
**Epic**: frontend-redesign-2026-12-14

## مسئله
build محلی به معنی فرانت قابل مصرف یا انتشار و live نیست؛ artifact باید زیر base میزبان و CSP واقعی قابل آزمون باشد.

## هدف
اجرای مسیر مربوط با API واقعی، حالات صادقانه، رابط انگلیسی/LTR و عدم پسرفت profile مستقل؛ پذیرش فقط با شواهد آزمون همین مرحله.

## داستان کاربر
- به‌عنوان نگهدارنده میزبان، archive و manifest/checksum دقیق می‌گیرم تا با shell و lock سازگار آن را مصرف کنم.

## الزام‌های ضروری
- npm ci/test/lint/build/test:e2e در Node >=24.20.0 <25؛ Python tests فقط حوزه تغییر علمی/قرارداد/packaging؛ DB آزمایشی
- QA 375×812 touch،768×1024،1280×800،1440×900،1920×1080؛ keyboard/focus/200%zoom/reducedmotion
- screenshots success/empty/loading/error و گزارش صریح fixture در برابر integration staging
- baseline اندازه bundle/startup/map/table با نمونه کنترل‌شده؛ ادعای درصد بهبود بدون اندازه‌گیری ممنوع
- package_frontend.py و verifier و manifest با entry JS/CSS/chunks صریح؛ hash همه فایل‌ها و no symlink/traversal
- archive استخراج‌شده زیر /workbench/ و routing/hash/dynamic assets و CSP آزموده؛ یکJS/یکCSS فعلی بدون هماهنگی شکسته نشود
- dirty=true فقط candidate محلی؛ version/commit/hash از شواهد؛ بدون جعل نسخه release
- گزارش آماده‌سازی upstream / integration میزبان / انتشار عمومی / استقرار live مستقل؛ release/deploy بدون مجوز جدا انجام نشود
- Gate3.5 builder/reviewer و security-engineer پس از auth/upload/API و قبل commit؛ تست archive قدیمی به رفتار profile تبدیل، نه حذف

## مطلوب پس از الزام‌ها
پرداخت بصری بیشتر یا بهینه‌سازی فقط پس از عبور رفتارهای پذیرش؛ هیچ صفحه اصلی یا سناریوی خطا اختیاری نیست.

## خارج دامنه
ساخت هویت/صف/ACL جدید در هسته، تغییر فایل S3Geo، فعال‌سازی عضویت عمومی، انتشار عمومی و deploy تولید. بازنویسی نامرتبط pipeline و مهاجرت framework مجاز نیست.

## داده و API
scripts/package_frontend.py و verify_frontend_archive.mjs موجود؛ shell S3Geo یکJS/یکCSS و نسخه/commit hardcode دارد. lock/CSP/images/staging/live مالک میزبان و خارج تغییر این مأموریت است.
جدول یا migration دیتابیس جدید در این مرحله تعریف نمی‌شود. Domain شناسه project/data/run را نگه می‌دارد؛ اعتبار هویت و مالکیت فقط از سرور می‌آید.

## UI
صفحه‌ها و states این feature در `.planning/design/screens/workbench-v2/` طراحی می‌شوند؛ UI انگلیسی، ریشه lang=en/dir=ltr؛ داده فارسی در محدوده مستقل حفظ می‌شود.

## لبه‌ها و معیار آزمون
- archive mismatch/missing chunk/checksum/base → verifier fail
- browser extracted candidate بدون سورس و زیر prefix درست
- دو profile و fixture two-user/two-project؛ authenticated live صرفاً در محیط مجاز
- HTML artifact خارج اجرای origin، stream handoff و محدودیت حافظه درست

## وابستگی‌ها
Featureهای مقدم: 01،02،03،04،05. ماتریس API و شرح کار میزبان: `docs/redesign-2026-12-14/contract-matrix.fa.md` و `host-dependencies.fa.md`.

## روش پذیرش
TDD رفتار جدید: ثبت Red واقعی → حداقل Green → refactor؛ contract fixture مشخص با staging/live یکی نیست. Design Gate پیش از production code؛ Gate3.5 و security review در مرحله مالک تغییر.

## Gate 1
- [x] مسئله و هدف مشخص؛ داستان کاربر؛ must/nice/out روشن.
- [x] قرارداد موجود از پیشنهادی جدا؛ migration داده جدید تعریف نشده.
- [x] حداقل سه حالت لبه و آزمون موفق/خطا؛ وابستگی و مالک روشن.
- [ ] تأیید طراحی concrete توسط کاربر و برنامه مشتق‌شده پیش از build.

ردیابی ممیزی: UX-01 تا UX-28.
