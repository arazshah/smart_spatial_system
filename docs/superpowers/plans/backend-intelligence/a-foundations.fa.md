# برنامهٔ اجرایی بستهٔ A: تثبیت هدف و ارزیابی مستقل

> برای مجریان: پس از تأیید، از مهارت `superpowers:executing-plans` یا روش subagent-driven مجاز استفاده شود؛ اجرا task-by-task و با TDD است.

**هدف:** تثبیت هدف و ارزیابی مستقل.
**معماری:** قراردادهای مستقل از provider/transport بالای هستهٔ GIS موجود؛ مسیر legacy حفظ می‌شود.
**فناوری:** Python، FastAPI و ابزارهای موجود پروژه؛ فناوری‌های storage/worker فقط در بستهٔ D افزوده می‌شوند.
**مشخصات:** [سند الزام‌ها](../../specs/2026-12-15-backend-spatial-intelligence-completion.fa.md).

**وضعیت:** A01/A02 در M0 و A03–A08 در M1 تکمیل و تأیید شدند. **وابستگی:** M0 تکمیل شده است.

## قواعد مشترک و تمرکز بازبینی

تمام قیود مشخصات و برنامهٔ مادر لازم‌الاجرا هستند. قراردادهای A01/A02 طبق گزارش M0 و A03–A08 طبق [گزارش M1](../../../evaluation/backend-intelligence/M1-report.fa.md) پیاده، آزموده و بازبینی شدند. نوع‌های تبادل در واژه‌نامهٔ مادر تعریف شده‌اند. هیچ helper تستی معیار موفقیت production را دور نمی‌زند. تغییر workspace سایر جلسات حفظ می‌شود.

پنج ورودی پرریسک: شرط مرکب/نفی فارسی؛ دادهٔ ناقص یا نسخهٔ تغییرکرده؛ هدف جدید همزمان با اجرا؛ worker/model قطع‌شده؛ داده/پاسخ مربوط به scope دیگر. تست هر مورد در task صاحب آن آمده است. آزمون‌های خطای storage، concurrency و side-effect با fixture ایزوله اجرا شوند.

## A01 — خط مبنا و مجموعهٔ مرجع

**فایل‌ها:** scripts/evaluate_backend_intelligence.py; tests/fixtures/backend_intelligence/manifest.json. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_intelligence_baseline.py`.
**ورودی/خروجی:** `evaluate_suite(manifest, runner) → EvaluationReport`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** خروجی مرجع، split، نسخه و dataset hash را ذخیره کند؛ ۱۲۰ سناریو طبق مشخصات و baseline چهار مسیر rule/LLM/legacy/adaptive ثبت شود. معیارها شامل requirement recall، false acceptance، clarification، repair success، latency و هزینه‌اند.
**پذیرش:** test_reference_split_has_no_source_family_leakage: هیچ خانوادهٔ مشترک بین splitها نباشد؛ unsupported پاسخ صحیح مجاز است.
**الزام‌ها:** R01,R23.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_intelligence_baseline.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## A02 — قراردادهای مسئله و نتیجه

**فایل‌ها:** smart_spatial_system/adaptive/problem_contracts.py; smart_spatial_system/adaptive/contracts.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_problem_contracts.py`.
**ورودی/خروجی:** `ProblemContract / AcceptanceContract / EvidenceRef / OutcomeAssessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** schema_version، source_span، subject DatasetRef، predicate/unit/method، mandatory، unknown و requested_output؛ واحد نامشخص با مقدار قطعی اشتباه نشود. نام‌های outcome از state اجرایی مستقل‌اند.
**پذیرش:** test_requirements_preserve_source_spans_and_unknown_units: span دقیق متن اصلی حفظ و schema ناشناخته رد شود.
**الزام‌ها:** R01,R02,R12.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_problem_contracts.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## A03 — فهم متن و استخراج الزام

**فایل‌ها:** smart_spatial_system/adaptive/intent.py; smart_spatial_system/adaptive/goals.py; smart_spatial_system/adaptive/providers.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_intent_contract.py`.
**ورودی/خروجی:** `interpret_request(query, data_profile, conversation) → ProblemContract`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** قواعد محدود و provider ساختاریافته به یک قرارداد برسند؛ هر بند الزام یا ambiguity یا unsupported شود. نفی، و/یا، کمینه/بیشینه، شرط چندمرحله‌ای، ارقام فارسی و نقش مبدأ/مقصد پوشش داده شوند. حد span و بندها مستقل از خروجی مدل حساب شود.
**پذیرش:** test_negated_compound_persian_request_loses_no_clause: هر شرط و نفی با span باقی بماند؛ mapping مبهم سؤال ایجاد کند.
**الزام‌ها:** R01,R06.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_intent_contract.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## A04 — اتصال هدف و پلن و پوشش

**فایل‌ها:** smart_spatial_system/adaptive/acceptance.py; smart_spatial_system/adaptive/controller.py; smart_spatial_system/adaptive/evaluation.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_acceptance_binding.py`.
**ورودی/خروجی:** `bind_acceptance(problem, spec, method_contracts) → AcceptanceContract; assess_coverage(contract, assessments) → OutcomeAssessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** معیار موفقیت از problem و قرارداد قابلیت بیاید؛ پلن فقط producer هر الزام را bind کند. خروجی‌داشتن به‌تنهایی requirement را satisfied نکند. مسیر initial LLM همان معیار rule-based را طی کند.
**پذیرش:** test_llm_initial_plan_has_independent_coverage: پلن صحیح با هدف متصل قابل تأیید و پلن حذف‌کنندهٔ شرط بدون اجرای GIS رد شود.
**الزام‌ها:** R02,R04.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_acceptance_binding.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## A05 — تغییر هدف اتمیک

**فایل‌ها:** smart_spatial_system/adaptive/goal_revisions.py; smart_spatial_system/adaptive/store.py; smart_spatial_system/adaptive/controller.py; api/routers/analysis_runs.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_goal_revision_atomicity.py`.
**ورودی/خروجی:** `revise_goal(run_id, expected_revision, amendment) → RunView`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** GoalAmendment فقط ورودی کاربر مجاز است؛ goal/plan/acceptance/invalidation/event یک transaction باشند. تغییر آستانهٔ کاربر با repair فنی اشتباه نشود. اگر planning بیرون transaction انجام شد، commit نهایی CAS داشته باشد.
**پذیرش:** test_rejected_amendment_rolls_back_goal_plan_and_artifacts: fault injection بین ثبت هدف و پلن هیچ revision نیمه‌کاره باقی نگذارد.
**الزام‌ها:** R03,R10.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_goal_revision_atomicity.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## A06 — ارزیابی معنایی فیلتر

**فایل‌ها:** smart_spatial_system/adaptive/validators/filtering.py; smart_spatial_system/adaptive/evaluation.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_semantic_filter_validator.py`.
**ورودی/خروجی:** `validate_filter(check_context) → Assessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** predicate چندشرطی روی دادهٔ مرجع مستقل ارزیابی و شناسهٔ مجموعهٔ انتظار با خروجی مقایسه شود؛ هم soundness و هم completeness، null و خروجی خالی بررسی شوند. evaluator از predicate planner نتیجهٔ درست را فرض نکند.
**پذیرش:** test_wrong_extra_and_missing_features_are_rejected: عارضه value=5 برای >10 و حذف عارضهٔ واجد شرط هر دو کشف شوند.
**الزام‌ها:** R04.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_semantic_filter_validator.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## A07 — ارزیابی nearest و فاصله

**فایل‌ها:** smart_spatial_system/adaptive/validators/distance.py; smart_spatial_system/adaptive/evaluation.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_semantic_distance_validator.py`.
**ورودی/خروجی:** `validate_distance(check_context) → Assessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** fixture کوچک با محاسبهٔ مرجع مستقل، کنترل nearest واقعی، k، ties، نقش‌ها، threshold و unmatched؛ برای دادهٔ بزرگ verification plan دقیق/نمونه‌ای همراه seed و محدودیت ادعا ثبت شود.
**پذیرش:** test_positive_but_wrong_nearest_is_rejected: عدد مثبت و CRS صحیح برای پذیرش کافی نباشند؛ tie مطابق قرارداد قبول شود.
**الزام‌ها:** R04,R07.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_semantic_distance_validator.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## A08 — ارزیابی امتیاز و رتبه

**فایل‌ها:** smart_spatial_system/adaptive/validators/ranking.py; smart_spatial_system/adaptive/evaluation.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_semantic_ranking_validator.py`.
**ورودی/خروجی:** `validate_ranking(check_context) → Assessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** RankingPolicy وزن/جهت/normalization/missing/tie را صریح کند؛ صفر دامنه، وزن منفی نامجاز، همهٔ دادهٔ مفقود و sensitivity نسبت به بازهٔ وزن بررسی شود؛ «بهترین» بی‌معیار سؤال ایجاد کند.
**پذیرش:** test_missing_risk_never_becomes_safe_or_top_rank: missing خطر امتیاز امن نسازد و rank در tie پایدار باشد.
**الزام‌ها:** R04,R13.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [x] `python -m pytest -q tests/test_semantic_ranking_validator.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [x] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [x] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [x] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [x] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## gate خروج از بسته

- [x] همهٔ taskها و آزمون‌هایشان همراه baseline دامنه پاس‌اند.
- [x] contract/schema جدید مستند و شواهد coverage و fault injection ثبت شده است.
- [x] بازبین مستقل blocker باز ندارد؛ محدودیت‌ها و موارد خارج از دامنه اعلام شده‌اند.
- [x] برنامهٔ مادر با شواهد واقعی به‌روز شده؛ هیچ checkbox صرفاً بر اساس وجود فایل علامت نخورده است.
