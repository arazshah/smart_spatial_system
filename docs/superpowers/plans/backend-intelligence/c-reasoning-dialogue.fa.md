# برنامهٔ اجرایی بستهٔ C: تصمیم مبتنی بر شواهد، گفت‌وگو و پاسخ

> برای مجریان: پس از تأیید، از مهارت `superpowers:executing-plans` یا روش subagent-driven مجاز استفاده شود؛ اجرا task-by-task و با TDD است.

**هدف:** تصمیم مبتنی بر شواهد، گفت‌وگو و پاسخ.
**معماری:** قراردادهای مستقل از provider/transport بالای هستهٔ GIS موجود؛ مسیر legacy حفظ می‌شود.
**فناوری:** Python، FastAPI و ابزارهای موجود پروژه؛ فناوری‌های storage/worker فقط در بستهٔ D افزوده می‌شوند.
**مشخصات:** [سند الزام‌ها](../../specs/2026-12-15-backend-spatial-intelligence-completion.fa.md).

**وضعیت:** تکمیل؛ gate عبور کرد. **گزارش شواهد:** [گزارش نهایی M3](../../../evaluation/backend-intelligence/M3-progress.fa.md). **وابستگی:** A و B تکمیل‌شده‌اند.

## قواعد مشترک و تمرکز بازبینی

تمام قیود مشخصات و برنامهٔ مادر لازم‌الاجرا هستند. مسیرها و interfaceهای جدید زیر پیشنهادی‌اند و هنوز پیاده نشده‌اند؛ نوع‌های تبادل در واژه‌نامهٔ مادر تعریف شده‌اند. هیچ helper تستی معیار موفقیت production را دور نمی‌زند. تغییر workspace سایر جلسات حفظ می‌شود.

پنج ورودی پرریسک: شرط مرکب/نفی فارسی؛ دادهٔ ناقص یا نسخهٔ تغییرکرده؛ هدف جدید همزمان با اجرا؛ worker/model قطع‌شده؛ داده/پاسخ مربوط به scope دیگر. تست هر مورد در task صاحب آن آمده است. آزمون‌های خطای storage، concurrency و side-effect با fixture ایزوله اجرا شوند.

## C01 — packet کامل شواهد

**فایل‌ها:** smart_spatial_system/adaptive/evidence.py; smart_spatial_system/adaptive/controller.py; smart_spatial_system/adaptive/providers.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_evidence_packets.py`.
**ورودی/خروجی:** `build_evidence(run, assessments, profiles) → EvidencePacket`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** packet شامل facts/unknowns/issue class/metrics/affected requirements/refs/versions باشد؛ projection provider از packet کامل کوچک‌تر و policy-aware باشد؛ secrets و هندسهٔ خام پیش‌فرض ممنوع.
**پذیرش:** test_repair_sees_relevant_metrics_without_secret_values: علت CRS یا missing به decision برسد بدون افشای credential.
**الزام‌ها:** R08,R17.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_evidence_packets.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## C02 — سیاست تصمیم بعدی

**فایل‌ها:** smart_spatial_system/adaptive/decision_policy.py; smart_spatial_system/adaptive/controller.py; smart_spatial_system/adaptive/providers.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_next_action_policy.py`.
**ورودی/خروجی:** `choose_next_action(run, evidence, budget) → DecisionRecord`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** CONTINUE/RETRY/PROBE/PATCH/ASK_USER/PARTIAL/STOP؛ قواعد قطعی برای failureهای شناخته‌شده مقدم، مدل اختیاری برای موارد باقی؛ تصمیم دارای rationale کوتاه و evidence ref باشد.
**پذیرش:** test_valid_empty_and_missing_coverage_choose_different_actions: خالی معتبر با نبود پوشش یکی نشود؛ hard failure از مدل override نگیرد.
**الزام‌ها:** R08.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_next_action_policy.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## C03 — اصلاح با سنجش پیشرفت

**فایل‌ها:** smart_spatial_system/adaptive/repair.py; smart_spatial_system/adaptive/lineage.py; smart_spatial_system/adaptive/controller.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_repair_progress.py`.
**ورودی/خروجی:** `assess_patch(problem, old_plan, proposal, evidence) → PatchAssessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** پیشرفت بر رفع issue و حفظ شروط سنجیده شود؛ cycle معنایی، تغییرات بی‌اثر، تکرار شکست و budget متوقف شوند. probe محدود و read-only با validator واقعی issue طراحی شود.
**پذیرش:** test_plan_hash_changes_without_issue_progress_stop: تعویض نام گره دورزدن no-progress نباشد؛ نتیجهٔ مستقل invalidate نشود.
**الزام‌ها:** R09.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_repair_progress.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## C04 — پرسش هدفمند و پاسخ ساختاریافته

**فایل‌ها:** smart_spatial_system/adaptive/dialogue.py; api/routers/analysis_runs.py; smart_spatial_system/adaptive/library.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_backend_dialogue.py`.
**ورودی/خروجی:** `build_question(ambiguity, problem) → Question; apply_answer(question_id, revision, answer) → GoalAmendment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** پرسش به slot/requirement متصل و پاسخ دارای نوع/واحد باشد؛ متن طبیعی با همان interpreter تفسیر شود؛ انقضا، stale answer و دو پاسخ همزمان کنترل شوند. مفهوم unknown برای کاربر قابل توضیح باشد.
**پذیرش:** test_answer_updates_only_target_slot_with_revision_check: پاسخ به واحد مساحت، سایر الزام‌ها را حذف نکند.
**الزام‌ها:** R10,R03.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_backend_dialogue.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## C05 — پاسخ متصل به شواهد

**فایل‌ها:** smart_spatial_system/adaptive/reporting.py; smart_spatial_system/adaptive/outputs.py; smart_spatial_system/application/services/scientific_report.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_grounded_backend_reports.py`.
**ورودی/خروجی:** `compose_grounded_result(run, outcome, artifacts, claims) → ResultEnvelope`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** Claim شامل متن/عدد/unit/evidence/limitations؛ count و denominator از دادهٔ accepted محاسبه شود. متن LLM اختیاری فقط renderer و فاقد اختیار افزودن ادعا باشد؛ پاسخ فارسی/انگلیسی و machine contract مشترک.
**پذیرش:** test_report_rejects_unsupported_numeric_claim_and_lists_unknowns: ۱۸ از ۲۴۰ باید به محاسبه متصل و missingها جدا گزارش شوند.
**الزام‌ها:** R11,R12.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_grounded_backend_reports.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## C06 — حافظهٔ محدود و ترجیحات

**فایل‌ها:** smart_spatial_system/adaptive/conversation_store.py; smart_spatial_system/adaptive/dialogue.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_scoped_conversation_memory.py`.
**ورودی/خروجی:** `load_context(scope, conversation_id) → ConversationContext; expire_context(now) → ExpiryReport`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** فقط ترجیحات مجاز/هدف/پاسخ‌های مرتبط با TTL پیش‌فرض ۳۰ روز و امکان opt-out؛ در context جدید دادهٔ کاربر قبلی وارد نشود؛ حذف conversation مانع log نگهداری اجباری با سیاست جدا نباشد.
**پذیرش:** test_scope_expiry_and_user_correction_override_old_preference: حافظهٔ کهنه الزام صریح جدید را override نکند.
**الزام‌ها:** R10,R17.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_scoped_conversation_memory.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## gate خروج از بسته

- [x] همهٔ taskها و آزمون‌هایشان همراه baseline دامنه پاس‌اند.
- [x] contract/schema جدید مستند و شواهد coverage و fault injection ثبت شده است.
- [x] بازبین مستقل blocker باز ندارد؛ محدودیت‌ها و موارد خارج از دامنه اعلام شده‌اند.
- [x] برنامهٔ مادر با شواهد واقعی به‌روز شده؛ هیچ checkbox صرفاً بر اساس وجود فایل علامت نخورده است.
