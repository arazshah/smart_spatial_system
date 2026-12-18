# برنامهٔ اجرایی بستهٔ B: دانش داده و اعتبار روش مکانی

> برای مجریان: پس از تأیید، از مهارت `superpowers:executing-plans` یا روش subagent-driven مجاز استفاده شود؛ اجرا task-by-task و با TDD است.

**هدف:** دانش داده و اعتبار روش مکانی.
**معماری:** قراردادهای مستقل از provider/transport بالای هستهٔ GIS موجود؛ مسیر legacy حفظ می‌شود.
**فناوری:** Python، FastAPI و ابزارهای موجود پروژه؛ فناوری‌های storage/worker فقط در بستهٔ D افزوده می‌شوند.
**مشخصات:** [سند الزام‌ها](../../specs/2026-12-15-backend-spatial-intelligence-completion.fa.md).

**وضعیت:** پیشنهادی؛ شروع نشده. **وابستگی:** A02؛ سپس اتصال کامل به A04 و validatorهای A.

## قواعد مشترک و تمرکز بازبینی

تمام قیود مشخصات و برنامهٔ مادر لازم‌الاجرا هستند. مسیرها و interfaceهای جدید زیر پیشنهادی‌اند و هنوز پیاده نشده‌اند؛ نوع‌های تبادل در واژه‌نامهٔ مادر تعریف شده‌اند. هیچ helper تستی معیار موفقیت production را دور نمی‌زند. تغییر workspace سایر جلسات حفظ می‌شود.

پنج ورودی پرریسک: شرط مرکب/نفی فارسی؛ دادهٔ ناقص یا نسخهٔ تغییرکرده؛ هدف جدید همزمان با اجرا؛ worker/model قطع‌شده؛ داده/پاسخ مربوط به scope دیگر. تست هر مورد در task صاحب آن آمده است. آزمون‌های خطای storage، concurrency و side-effect با fixture ایزوله اجرا شوند.

## B01 — ارجاع نسخه‌دار داده

**فایل‌ها:** smart_spatial_system/adaptive/datasets.py; smart_spatial_system/adaptive/context.py; smart_spatial_system/adaptive/execution.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_dataset_references.py`.
**ورودی/خروجی:** `resolve_dataset(reference, scope) → DatasetRef; read_batch(ref, cursor) → Batch`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** DatasetRef خصوصی شامل id/version/hash/schema_ref/provenance_ref؛ داده در حافظهٔ run و prompt حمل نشود. مسیر inline کوچک حفظ و به همان registry وارد شود. source reference پس از ACL resolve شود.
**پذیرش:** test_large_reference_is_not_materialized_in_run_payload: حجم state تابع اندازهٔ dataset نباشد؛ دسترسی scope دیگر رد شود.
**الزام‌ها:** R05,R17,R18.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_dataset_references.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## B02 — پروفایل کیفیت داده

**فایل‌ها:** smart_spatial_system/adaptive/profiling.py; smart_spatial_system/adaptive/context.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_data_quality_profiles.py`.
**ورودی/خروجی:** `profile_dataset(ref, policy) → DataProfile`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** schema، null، range، هندسهٔ خالی/نامعتبر، duplicate، extent، precision و coverage؛ روش exact یا sample، seed و تعداد بررسی‌شده ثبت شود. metadata منبع از credential جدا نگهداری شود.
**پذیرش:** test_sampled_profile_never_claims_full_coverage: profile نمونه‌ای ادعای قطعیت برای کل داده نکند و هندسهٔ خراب گزارش شود.
**الزام‌ها:** R05,R12.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_data_quality_profiles.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## B03 — تطبیق معنایی لایه و فیلد

**فایل‌ها:** smart_spatial_system/adaptive/semantic_binding.py; orchestrator/planning/semantic_planning_context.py; orchestrator/planning/postgis_semantic_resolver.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_semantic_data_binding.py`.
**ورودی/خروجی:** `bind_data(problem, profiles, dictionary) → BoundProblem`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** reuse لایهٔ معنایی موجود از طریق adapter؛ واحد، enum، alias فارسی/انگلیسی، feature identity و mapping evidence ذخیره شود؛ دو فیلد محتمل به انتخاب خاموش منجر نشوند.
**پذیرش:** test_ambiguous_area_units_require_clarification: area مترمربع/هکتار با شاهد تفکیک و فقدان شاهد unknown بماند.
**الزام‌ها:** R06.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_semantic_data_binding.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## B04 — زمان و منشأ علمی

**فایل‌ها:** smart_spatial_system/adaptive/provenance.py; smart_spatial_system/adaptive/datasets.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_temporal_provenance.py`.
**ورودی/خروجی:** `assess_temporal_compatibility(problem, provenance) → FeasibilityAssessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** source/version/license، observed_at/valid_from/valid_to و روش تولید ثبت شوند؛ تاریخ فایل با تاریخ مشاهده یکی فرض نشود؛ منابع ناهمزمان هشدار/رد متناسب با الزام بگیرند.
**پذیرش:** test_old_network_cannot_silently_support_current_access_claim: تاریخ قدیمی یا نامعلوم در نتیجه پنهان نشود.
**الزام‌ها:** R14.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_temporal_provenance.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## B05 — قرارداد روش و امکان‌سنجی

**فایل‌ها:** smart_spatial_system/adaptive/methods.py; smart_spatial_system/adaptive/feasibility.py; orchestrator/planning/op_catalog.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_method_feasibility.py`.
**ورودی/خروجی:** `assess_feasibility(problem, profiles, catalog) → FeasibilityAssessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** MethodContract شامل geometry/unit/CRS/area_of_use/side_effect/limits/validator/cost_class؛ فاصله مستقیم، geodesic، network و travel_time جدا باشند. دانش علمی موجود adapter بگیرد؛ هیچ روش نامعتبر با confidence مدل مجاز نشود.
**پذیرش:** test_metric_crs_outside_valid_region_is_not_certified: متری‌بودن کافی نباشد؛ روش شبکه‌ای بدون شبکه قابل اجرا اعلام نشود.
**الزام‌ها:** R07,R19.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_method_feasibility.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## B06 — اجرای کنترل‌شدهٔ تبدیل و کیفیت

**فایل‌ها:** smart_spatial_system/adaptive/data_preparation.py; smart_spatial_system/adaptive/lineage.py; smart_spatial_system/adaptive/controller.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_data_preparation_policy.py`.
**ورودی/خروجی:** `propose_preparation(bound_problem, feasibility) → PreparationProposal`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** repair geometry، transform، enum/unit conversion فقط با policy و snapshot جدید؛ اصل داده immutable، feature identity و lineage حفظ شوند. تغییر مخرب یا فرض علمی تازه به‌عنوان تبدیل فنی پنهان نشود.
**پذیرش:** test_geometry_repair_records_loss_and_preserves_original: تغییر مساحت/شمار با آستانهٔ policy سنجیده و اصل قابل بازیابی بماند.
**الزام‌ها:** R05,R07,R15.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_data_preparation_policy.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## B07 — مدل عدم قطعیت

**فایل‌ها:** smart_spatial_system/adaptive/uncertainty.py; smart_spatial_system/adaptive/problem_contracts.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_uncertainty_propagation.py`.
**ورودی/خروجی:** `propagate_uncertainty(inputs, method, assessment) → UncertaintyAssessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** چهار بعد فهم/داده/روش/محاسبه جدا؛ unknown با صفر جایگزین نشود؛ confidence مدل به فاصلهٔ اطمینان علمی تبدیل نشود. دادهٔ missing در aggregate دارای denominator و count روشن باشد.
**پذیرش:** test_missing_data_and_model_confidence_are_not_numeric_certainty: احتمال provider به صحت علمی تعبیر نشود.
**الزام‌ها:** R12.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_uncertainty_propagation.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## gate خروج از بسته

- [ ] همهٔ taskها و آزمون‌هایشان همراه baseline دامنه پاس‌اند.
- [ ] contract/schema جدید مستند و شواهد coverage و fault injection ثبت شده است.
- [ ] بازبین مستقل blocker باز ندارد؛ محدودیت‌ها و موارد خارج از دامنه اعلام شده‌اند.
- [ ] برنامهٔ مادر با شواهد واقعی به‌روز شده؛ هیچ checkbox صرفاً بر اساس وجود فایل علامت نخورده است.
