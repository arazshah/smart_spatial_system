# Spec: درخواست علمی و اجرای قابل‌پیگیری

**Created**: 2026-12-14
**Status**: draft — تکمیل بررسی Gate 1؛ تأیید طراحی کاربر در انتظار
**Author**: تیم پروژه / Codex
**Epic**: frontend-redesign-2026-12-14

## مسئله
انتخاب اولین فایل و حدس band می‌تواند نتیجه علمی غلط بسازد؛ timeout نیز نباید شکست job یا مجوز ارسال مجدد تلقی شود.

## هدف
اجرای مسیر مربوط با API واقعی، حالات صادقانه، رابط انگلیسی/LTR و عدم پسرفت profile مستقل؛ پذیرش فقط با شواهد آزمون همین مرحله.

## داستان کاربر
- به‌عنوان تحلیلگر، ورودی/نقش/band/واحد/CRS و برنامه را می‌بینم تا تحلیل قابل‌اعتماد اجرا کنم.
- به‌عنوان کاربر job طولانی، با refresh یا قطع ارتباط شناسه معتبر اجرا را دوباره پیگیری می‌کنم.

## الزام‌های ضروری
- query دارای label؛ انتخاب صریح شناسه داده و نقش Input/Boundary/Reference؛ تک/چندمنبع قرارداد جدا
- حذف inferBandMapFromQuery و fallback اولین فایل در payload؛ red/nir فقط mapping معتبر با شماره‌گذاری و منشأ metadata
- پارامتر/واحد/CRS فقط با قرارداد قابل ارسال؛ فیلد unsupported مسدود با دلیل، بدون حذف خاموش
- preview fingerprint تمام query/input/role/band/parameter؛ stale بلافاصله و پاسخ دیررس بی‌اثر
- local validation/draft از server execution plan متمایز؛ hosted preview موجود v1 فقط بعد adapter واقعی
- Run و Ctrl/Cmd+Enter یک guard مشترک session/project/input/validation/busy با قفل همزمان قبل await
- submit async ID پایدار؛ poll bounded backoff، stop روی logout/unmount؛ job state از سرور
- retry نامطمئن همان idempotency key/payload؛ Run again کلید تازه و provenance؛ 504/network → status unknown
- Cancel فقط API مالکیت‌دار و ack واقعی؛ abort انتقال cancel محاسبه نیست؛ race با status نهایی reconcile

## مطلوب پس از الزام‌ها
پرداخت بصری بیشتر یا بهینه‌سازی فقط پس از عبور رفتارهای پذیرش؛ هیچ صفحه اصلی یا سناریوی خطا اختیاری نیست.

## خارج دامنه
ساخت هویت/صف/ACL جدید در هسته، تغییر فایل S3Geo، فعال‌سازی عضویت عمومی، انتشار عمومی و deploy تولید. بازنویسی نامرتبط pipeline و مهاجرت framework مجاز نیست.

## داده و API
upstream POST /query همگام و /planner/intent دارد. hosted /api/v1/analysis-jobs و /query با 202 و idempotency موجود؛ schema فعلی project_id/dataset_ids/query/operation/distance_m/idempotency_key و extra=forbid است. band/roles/CRS/provenance و cancel و detail کامل کار S3Geo هستند؛ صف دوم ساخته نمی‌شود.
جدول یا migration دیتابیس جدید در این مرحله تعریف نمی‌شود. Domain شناسه project/data/run را نگه می‌دارد؛ اعتبار هویت و مالکیت فقط از سرور می‌آید.

## UI
صفحه‌ها و states این feature در `.planning/design/screens/workbench-v2/` طراحی می‌شوند؛ UI انگلیسی، ریشه lang=en/dir=ltr؛ داده فارسی در محدوده مستقل حفظ می‌شود.

## لبه‌ها و معیار آزمون
- تست payload regression: پرسش NDVI بدون mapping نباید red=1/nir=2 بسازد
- تغییر فرم هنگام preview و پاسخ خارج ترتیب → آماده نبودن فرم جدید
- double click + shortcut busy → یک submit؛ network after acceptance → بدون duplicate
- job طولانی + refresh → observe ID؛ cancel/completion race مطابق terminal واقعی
- unknown error/HTML/401/403/409/415/422/429/503/504 → متن امن و اقدام جدا

## وابستگی‌ها
Featureهای مقدم: 01،02. ماتریس API و شرح کار میزبان: `docs/redesign-2026-12-14/contract-matrix.fa.md` و `host-dependencies.fa.md`.

## روش پذیرش
TDD رفتار جدید: ثبت Red واقعی → حداقل Green → refactor؛ contract fixture مشخص با staging/live یکی نیست. Design Gate پیش از production code؛ Gate3.5 و security review در مرحله مالک تغییر.

## Gate 1
- [x] مسئله و هدف مشخص؛ داستان کاربر؛ must/nice/out روشن.
- [x] قرارداد موجود از پیشنهادی جدا؛ migration داده جدید تعریف نشده.
- [x] حداقل سه حالت لبه و آزمون موفق/خطا؛ وابستگی و مالک روشن.
- [ ] تأیید طراحی concrete توسط کاربر و برنامه مشتق‌شده پیش از build.

ردیابی ممیزی: UX-06،07،16،17.
