# Spec: قرارداد، پوسته و نشست

**Created**: 2026-12-14
**Status**: draft — تکمیل بررسی Gate 1؛ تأیید طراحی کاربر در انتظار
**Author**: تیم پروژه / Codex
**Epic**: frontend-redesign-2026-12-14

## مسئله
کاربر باید وضعیت ورود و پروژه را بفهمد و مسیرهای اصلی را بدون گم‌کردن زمینه دنبال کند؛ signed-out نباید شکست تحلیل معرفی شود.

## هدف
اجرای مسیر مربوط با API واقعی، حالات صادقانه، رابط انگلیسی/LTR و عدم پسرفت profile مستقل؛ پذیرش فقط با شواهد آزمون همین مرحله.

## داستان کاربر
- به‌عنوان تحلیلگر تازه‌وارد، مسیر Sign in و سپس Create project را می‌خواهم تا کار را بدون اعلان خطای جعلی شروع کنم.
- به‌عنوان کاربر دارای نشست منقضی، می‌خواهم draft همان پروژه بماند و پس از ورود ادامه دهم.

## الزام‌های ضروری
- adapter واحد domain برای hosted/self-hosted؛ حفظ transport cookie/CSRF/downloadSink و legacy 1.0.0
- پوسته انگلیسی LTR با برند runtime، ناوبری Projects / Data / Analysis / Map / Results / History و Account
- session loading/signed-out/authenticated/expired/forbidden مستقل از job و connection؛ 403 ورود مجدد خودکار ندارد
- capability allowed/denied/unknown با reason؛ hosted unknown مجوز نیست؛ self-hosted معتبر حفظ شود
- primitives مشترک Button/Input/Select/Dialog/Drawer/Tabs/Toast/EmptyState/Status؛ dialog نام، trap، Escape و restore focus
- draft فقط حافظه scoped به user/project؛ logout/change-account پاک‌سازی داده حساس؛ preferences غیرحساس محلی
- hash URL برای project/data/run و Back/Forward/refresh؛ مسیر نامعتبر خطای مشخص؛ هیچ شناسه‌ای مجوز نیست

## مطلوب پس از الزام‌ها
پرداخت بصری بیشتر یا بهینه‌سازی فقط پس از عبور رفتارهای پذیرش؛ هیچ صفحه اصلی یا سناریوی خطا اختیاری نیست.

## خارج دامنه
ساخت هویت/صف/ACL جدید در هسته، تغییر فایل S3Geo، فعال‌سازی عضویت عمومی، انتشار عمومی و deploy تولید. بازنویسی نامرتبط pipeline و مهاجرت framework مجاز نیست.

## داده و API
bootstrap و session/actions فعلی میزبان قرارداد واکنشی ندارند؛ نسخه additive پیشنهادی فقط بعد از توافق مصرف می‌شود. هیچ فرم رمز واقعی در هسته ساخته نمی‌شود.
جدول یا migration دیتابیس جدید در این مرحله تعریف نمی‌شود. Domain شناسه project/data/run را نگه می‌دارد؛ اعتبار هویت و مالکیت فقط از سرور می‌آید.

## UI
صفحه‌ها و states این feature در `.planning/design/screens/workbench-v2/` طراحی می‌شوند؛ UI انگلیسی، ریشه lang=en/dir=ltr؛ داده فارسی در محدوده مستقل حفظ می‌شود.

## لبه‌ها و معیار آزمون
- 401 هنگام فرم → حفظ draft همان هویت؛ تغییر حساب → پاک‌سازی
- unknown/denied → mutation غیرفعال با دلیل؛ policy سرور پابرجا
- dialog: Tab/Shift+Tab/Escape/restore؛ کنترل LTR با نام پروژه فارسی
- legacy host بدون extension → پیام نیاز به integration؛ self-hosted بدون حلقه ورود

## وابستگی‌ها
Featureهای مقدم: —. ماتریس API و شرح کار میزبان: `docs/redesign-2026-12-14/contract-matrix.fa.md` و `host-dependencies.fa.md`.

## روش پذیرش
TDD رفتار جدید: ثبت Red واقعی → حداقل Green → refactor؛ contract fixture مشخص با staging/live یکی نیست. Design Gate پیش از production code؛ Gate3.5 و security review در مرحله مالک تغییر.

## Gate 1
- [x] مسئله و هدف مشخص؛ داستان کاربر؛ must/nice/out روشن.
- [x] قرارداد موجود از پیشنهادی جدا؛ migration داده جدید تعریف نشده.
- [x] حداقل سه حالت لبه و آزمون موفق/خطا؛ وابستگی و مالک روشن.
- [ ] تأیید طراحی concrete توسط کاربر و برنامه مشتق‌شده پیش از build.

ردیابی ممیزی: UX-01،02،09،10،11،12،22،23،24،25،26،27.
