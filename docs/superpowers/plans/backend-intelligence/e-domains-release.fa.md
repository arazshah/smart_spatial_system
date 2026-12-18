# برنامهٔ اجرایی بستهٔ E: گسترش دامنه، ارزیابی مدل و تحویل نهایی

> برای مجریان: پس از تأیید، از مهارت `superpowers:executing-plans` یا روش subagent-driven مجاز استفاده شود؛ اجرا task-by-task و با TDD است.

**هدف:** گسترش دامنه، ارزیابی مدل و تحویل نهایی.
**معماری:** قراردادهای مستقل از provider/transport بالای هستهٔ GIS موجود؛ مسیر legacy حفظ می‌شود.
**فناوری:** Python، FastAPI و ابزارهای موجود پروژه؛ فناوری‌های storage/worker فقط در بستهٔ D افزوده می‌شوند.
**مشخصات:** [سند الزام‌ها](../../specs/2026-12-15-backend-spatial-intelligence-completion.fa.md).

**وضعیت:** پیشنهادی؛ شروع نشده. **وابستگی:** A تا D؛ شاخه‌های E01/E02 پس از قراردادهای B و D01 قابل آغازند.

## قواعد مشترک و تمرکز بازبینی

تمام قیود مشخصات و برنامهٔ مادر لازم‌الاجرا هستند. مسیرها و interfaceهای جدید زیر پیشنهادی‌اند و هنوز پیاده نشده‌اند؛ نوع‌های تبادل در واژه‌نامهٔ مادر تعریف شده‌اند. هیچ helper تستی معیار موفقیت production را دور نمی‌زند. تغییر workspace سایر جلسات حفظ می‌شود.

پنج ورودی پرریسک: شرط مرکب/نفی فارسی؛ دادهٔ ناقص یا نسخهٔ تغییرکرده؛ هدف جدید همزمان با اجرا؛ worker/model قطع‌شده؛ داده/پاسخ مربوط به scope دیگر. تست هر مورد در task صاحب آن آمده است. آزمون‌های خطای storage، concurrency و side-effect با fixture ایزوله اجرا شوند.

## E01 — تحلیل شبکه‌ای در چرخهٔ مشترک

**فایل‌ها:** smart_spatial_system/adaptive/domain_adapters/network.py; plugins/network_routing.py; plugins/network_accessibility.py; orchestrator/planning/op_catalog.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_adaptive_network_analysis.py`.
**ورودی/خروجی:** `register_network_methods(catalog) → None; validate_network_result(context) → Assessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** reuse find_shortest_path/service_area موجود؛ graph version/cost unit/direction/connectivity/snapping و محدودیت mode بررسی شوند؛ زمان سفر فقط با cost زمانی معتبر؛ نبود راه با نبود داده یکی نشود.
**پذیرش:** test_directly_near_but_network_far_and_disconnected_are_distinguished: graph fixture مرجع مسیر/زمان مستقل داشته باشد.
**الزام‌ها:** R21,R07.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_adaptive_network_analysis.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E02 — تحلیل علمی رستری در چرخهٔ مشترک

**فایل‌ها:** smart_spatial_system/adaptive/domain_adapters/raster.py; smart_spatial_system/application/services/scientific_workflow.py; smart_spatial_system/application/services/scientific_remote_sensing.py; smart_spatial_system/application/services/scientific_requirements.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_adaptive_scientific_raster.py`.
**ورودی/خروجی:** `register_raster_methods(catalog) → None; validate_raster_result(context) → Assessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** reuse سرویس علمی و پلاگین‌ها؛ band provenance/units/nodata/cloud/temporal alignment و resolution/resampling بررسی شوند؛ NDVI/NDMI/statistics شروع integration و ادعاهای علمی فراتر unsupported صریح بمانند.
**پذیرش:** test_nodata_cloud_and_wrong_band_mapping_cannot_produce_certified_index: raster و vector تحت goal/coverage/result مشترک باشند.
**الزام‌ها:** R22,R14.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_adaptive_scientific_raster.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E03 — قرارداد آثار جانبی و export

**فایل‌ها:** smart_spatial_system/adaptive/effects.py; smart_spatial_system/adaptive/authorization.py; smart_spatial_system/adaptive/controller.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_controlled_side_effects.py`.
**ورودی/خروجی:** `prepare_effect(intent, authorization) → EffectToken; reconcile_effect(token) → EffectStatus`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** اول export به فضای خصوصی خود سامانه؛ هر effect دارای idempotency key/intent/outbox/receipt باشد؛ SQL نوشتنی و مقصد خارجی پیش‌فرض غیرفعال بمانند و با policy جدا فعال شوند. exactly-once عمومی ادعا نشود؛ قابلیت unsupported شفاف.
**پذیرش:** test_crash_after_effect_before_receipt_requires_reconciliation_not_replay: double export/نوشتن خارجی نامجاز رخ ندهد.
**الزام‌ها:** R19.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_controlled_side_effects.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E04 — سازگاری application service و API

**فایل‌ها:** smart_spatial_system/adaptive/application.py; smart_spatial_system/adaptive/library.py; api/routers/analysis_runs.py; api/host_integration.py; s3geo/__init__.py; smart_spatial_system/application/services/query_execution_service.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_backend_compatibility_contracts.py`.
**ورودی/خروجی:** `AnalysisApplication.submit(request, scope) → RunView; result(run_ref) → ResultEnvelope`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** library/HTTP/MCP از facade مشترک در حالت جدید؛ legacy adapter با رفتار پیش‌فرض محفوظ. OpenAPI، errors typed، polling/cursor و schema_version مستند؛ هیچ UI ساخته نشود.
**پذیرش:** test_same_request_across_api_and_library_has_same_problem_and_acceptance: احراز هویت transport دور زده نشود و baseline قدیمی پاس بماند.
**الزام‌ها:** R24,R02.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_backend_compatibility_contracts.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E05 — benchmark مدل و کالیبراسیون

**فایل‌ها:** scripts/evaluate_backend_intelligence.py; smart_spatial_system/adaptive/calibration.py; smart_spatial_system/adaptive/providers.py; docs/evaluation/backend-intelligence/. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_calibration_admission.py`.
**ورودی/خروجی:** `evaluate_provider(dataset, provider, policy) → CalibrationReport; admit_profile(report, scope) → CalibrationProfile`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** baseline قواعد/بدون decision model با مدل‌های مجاز مقایسه؛ کیفیت الزام، false accept، abstain، repair، cost/latency و confidence reliability؛ فارسی/انگلیسی جدا. آستانه روی tuning و تأیید روی holdout؛ نمونهٔ ناکافی auto-act را فعال نکند. تماس پولی نیازمند budget صریح اپراتور است.
**پذیرش:** test_synthetic_or_wrong_scope_calibration_cannot_enable_auto_act: profile باید hash گزارش، dataset split و model/prompt/schema version داشته باشد.
**الزام‌ها:** R23,R12.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_calibration_admission.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E06 — آزمون بار و خرابی و آمادگی انتشار

**فایل‌ها:** scripts/benchmark_backend_runtime.py; tests/test_backend_release_gates.py; docs/handoffs/backend-intelligence/; .github/workflows/publish.yml; scripts/verify_host_release.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_backend_release_gates.py`.
**ورودی/خروجی:** `verify_release_candidate(manifest, reports) → ReleaseReadinessReport`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** ۲۰ context ×۵ run، datasets بزرگ، worker kill، DB/object-store outage، cancel race، provider timeout، migration/replay و cost cap؛ گزارش منابع سخت‌افزاری و bottleneck. wheel خارج checkout، legacy baseline، host contract و rollout/rollback آزمایشی؛ نسخهٔ انتشار بعد از بررسی breaking changes تعیین شود، نه فرض 0.9.1.
**پذیرش:** test_release_requires_semantic_safety_and_recovery_evidence: شمار تست بالا جای معیار معنایی یا گزارش benchmark را نگیرد.
**الزام‌ها:** R16,R18,R24.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_backend_release_gates.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E07 — تحویل و rollout کنترل‌شده

**فایل‌ها:** docs/handoffs/backend-intelligence/operator-guide.fa.md; docs/handoffs/backend-intelligence/s3geo-integration.fa.md; docs/handoffs/backend-intelligence/release-evidence.fa.md. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_release_manifest_completeness.py`.
**ورودی/خروجی:** `ReleaseManifest / OperatorChecklist / HostAcceptanceMatrix`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** حالت rollout: shadow بدون پاسخ عملیاتی جدید، سپس دامنهٔ محدود، سپس auto-act فقط در scope کالیبره؛ feature flag و kill switch. وضعیت نصب/فعال‌سازی/انتشار/استقرار جدا ثبت شود؛ merge/PyPI/deploy فقط با مجوز مستقل همان زمان.
**پذیرش:** test_handoff_lists_enabled_domains_limits_and_rollback: هیچ قابلیت اجرا‌نشده در تحویل فعال اعلام نشود.
**الزام‌ها:** R24,R23.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_release_manifest_completeness.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## gate خروج از بسته

- [ ] همهٔ taskها و آزمون‌هایشان همراه baseline دامنه پاس‌اند.
- [ ] contract/schema جدید مستند و شواهد coverage و fault injection ثبت شده است.
- [ ] بازبین مستقل blocker باز ندارد؛ محدودیت‌ها و موارد خارج از دامنه اعلام شده‌اند.
- [ ] برنامهٔ مادر با شواهد واقعی به‌روز شده؛ هیچ checkbox صرفاً بر اساس وجود فایل علامت نخورده است.
