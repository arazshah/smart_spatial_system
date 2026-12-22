# برنامهٔ اجرایی بستهٔ D: اجرای پایدار، دادهٔ بزرگ و کنترل عملیاتی

> برای مجریان: پس از تأیید، از مهارت `superpowers:executing-plans` یا روش subagent-driven مجاز استفاده شود؛ اجرا task-by-task و با TDD است.

**هدف:** اجرای پایدار، دادهٔ بزرگ و کنترل عملیاتی.
**معماری:** قراردادهای مستقل از provider/transport بالای هستهٔ GIS موجود؛ مسیر legacy حفظ می‌شود.
**فناوری:** Python، FastAPI و ابزارهای موجود پروژه؛ فناوری‌های storage/worker فقط در بستهٔ D افزوده می‌شوند.
**مشخصات:** [سند الزام‌ها](../../specs/2026-12-15-backend-spatial-intelligence-completion.fa.md).

**وضعیت:** D01–D09 پیاده‌سازی شد؛ Gate خروج بسته شد. شواهد نهایی در [گزارش M4](../../../evaluation/backend-intelligence/M4-progress.fa.md) است. **وابستگی:** A02 و B01؛ ادغام نهایی پس از C انجام شد.

## قواعد مشترک و تمرکز بازبینی

تمام قیود مشخصات و برنامهٔ مادر لازم‌الاجرا هستند. مسیرها و interfaceهای جدید زیر پیشنهادی‌اند و هنوز پیاده نشده‌اند؛ نوع‌های تبادل در واژه‌نامهٔ مادر تعریف شده‌اند. هیچ helper تستی معیار موفقیت production را دور نمی‌زند. تغییر workspace سایر جلسات حفظ می‌شود.

پنج ورودی پرریسک: شرط مرکب/نفی فارسی؛ دادهٔ ناقص یا نسخهٔ تغییرکرده؛ هدف جدید همزمان با اجرا؛ worker/model قطع‌شده؛ داده/پاسخ مربوط به scope دیگر. تست هر مورد در task صاحب آن آمده است. آزمون‌های خطای storage، concurrency و side-effect با fixture ایزوله اجرا شوند.

## D01 — مرزهای runtime و تفکیک کنترل‌گر

**فایل‌ها:** smart_spatial_system/adaptive/runtime_ports.py; smart_spatial_system/adaptive/controller.py; smart_spatial_system/adaptive/execution.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_runtime_port_contract.py`.
**ورودی/خروجی:** `StepExecutor.execute(step_request) → StepOutcome; RunRepository.commit(change) → RunView`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** controller facade بماند؛ business logic به goal/acceptance/evidence/repair منتقل شود. adapter فعلی حفظ و وابستگی به helper خصوصی در یک فایل محصور شود؛ قرارداد kernel با version gate آزموده شود.
**پذیرش:** test_one_runtime_authority_per_run: bridge دوبار capability را اجرا نکند و نسخهٔ ناسازگار fail-closed شود.
**الزام‌ها:** R15,R16.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_runtime_port_contract.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## D02 — worker و محدودیت منابع

**فایل‌ها:** smart_spatial_system/adaptive/workers.py; smart_spatial_system/host_worker.py; smart_spatial_system/adaptive/execution.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_worker_lifecycle.py`.
**ورودی/خروجی:** `WorkerSupervisor.start(attempt, limits) → WorkerHandle; terminate(handle) → TerminationReceipt`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** اجرای plugin در process خصوصی؛ timeout/CPU/RAM حددار؛ cancel grace پیش‌فرض ۵ ثانیه و سپس terminate؛ موفقیت kill بدون تأیید پایان اعلام نشود. side effect نامعلوم reconciliation بخواهد.
**پذیرش:** test_blocked_plugin_timeout_releases_capacity_after_confirmed_death: thread رهاشده worker سالم تلقی نشود.
**الزام‌ها:** R16,R17.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_worker_lifecycle.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## D03 — صف و انصاف و بودجهٔ مشترک

**فایل‌ها:** smart_spatial_system/adaptive/scheduler.py; smart_spatial_system/adaptive/dispatcher.py; smart_spatial_system/adaptive/runtime_ports.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_scheduler_fairness.py`.
**ورودی/خروجی:** `Scheduler.enqueue(run_ref) → QueueReceipt; claim_ready(worker) → Lease`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** queue cap پیش‌فرض ۵ run در context با خطای resource_busy/Retry-After؛ یک invocation/context؛ منابع legacy/adaptive در hosted از admission مشترک استفاده کنند. worker مستقل از HTTP lifespan و renewable lease باشد.
**پذیرش:** test_slow_context_does_not_starve_others_or_exceed_shared_cap: ۲۰ context و disconnect/restart پوشش داده شوند.
**الزام‌ها:** R16,R18.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_scheduler_fairness.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## D04 — ذخیرهٔ قابل رشد و migration

**فایل‌ها:** smart_spatial_system/adaptive/storage/sqlite.py; smart_spatial_system/adaptive/storage/postgres.py; smart_spatial_system/adaptive/storage/artifacts.py; smart_spatial_system/adaptive/store.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_storage_backend_parity.py`.
**ورودی/خروجی:** `RunRepository / ArtifactRepository / MigrationService`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** SQLite برای local حفظ؛ PostgreSQL برای hosted multi-worker؛ object store خصوصی سازگار با S3 با checksums و manifest commit. dual-write ممنوع؛ export/import versioned و rollback snapshot فراهم شود. هیچ migration مخرب خودکار نباشد.
**پذیرش:** test_repository_contract_and_interrupted_migration_preserve_run: state/event/manifest اتمیک و migration نیمه‌کاره قابل ازسرگیری باشد.
**الزام‌ها:** R16,R18,R24.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_storage_backend_parity.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## D05 — دسترسی و data policy سراسری

**فایل‌ها:** smart_spatial_system/adaptive/authorization.py; smart_spatial_system/adaptive/bootstrap.py; smart_spatial_system/adaptive/access.py; api/routers/analysis_runs.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_backend_authorization_matrix.py`.
**ورودی/خروجی:** `authorize(scope, action, resource) → AuthorizationDecision; project_provider_data(packet, policy) → ProviderContext`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** ماتریس read/execute/resume/probe/cancel/export/provider؛ ACL روی source و artifact و revoke حین run؛ provider allowlist و data residency و retention مقصد در policy. auth واقعی از میزبان تزریق شود، نه header دلخواه.
**پذیرش:** test_revoked_source_and_cross_scope_resume_never_execute_or_leak: revoke پیش از مرحلهٔ بعد اثر کند و فیلد حساس وارد prompt نشود.
**الزام‌ها:** R17.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_backend_authorization_matrix.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## D06 — بودجه و هزینهٔ قابل حسابرسی

**فایل‌ها:** smart_spatial_system/adaptive/budgets.py; smart_spatial_system/adaptive/providers.py; smart_spatial_system/adaptive/controller.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_backend_budgets.py`.
**ورودی/خروجی:** `reserve_budget(run, estimate, price_version) → Reservation; settle_budget(reservation, usage) → BudgetLedger`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** زمان مدل/اجرای GIS/صف جدا؛ max calls/bytes/tokens/money/storage/CPU؛ reserve و settlement اتمیک با نرخ نسخه‌دار؛ نرخ نامعلوم با cap پولی fail-closed بماند. deadline از submit؛ timeout داخلی provider اجباری.
**پذیرش:** test_concurrent_reservations_cannot_overspend_and_unknown_price_blocks: crash بعد reserve موجب خرج دوبارهٔ مجاز نشود.
**الزام‌ها:** R20.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_backend_budgets.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## D07 — manifest و replay

**فایل‌ها:** smart_spatial_system/adaptive/reproducibility.py; smart_spatial_system/adaptive/controller.py; smart_spatial_system/adaptive/providers.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_analysis_replay.py`.
**ورودی/خروجی:** `create_manifest(run) → RunManifest; replay(manifest, mode) → ReplayReport`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** مدل/provider/prompt/schema/data/plugin/config hash، seed و محیط ثبت شوند؛ secrets ذخیره نشوند. replay محاسباتی از artifact/plan، و replay مدل به‌عنوان اجرای تازه و potentially nondeterministic جدا باشد؛ ناسازگاری resume migration/admission بخواهد.
**پذیرش:** test_changed_model_or_plugin_never_silently_resumes_old_run: تغییر نسخه صریح و خروجی قبلی immutable بماند.
**الزام‌ها:** R15.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_analysis_replay.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## D08 — پایش و audit قابل استفاده

**فایل‌ها:** smart_spatial_system/adaptive/telemetry.py; smart_spatial_system/adaptive/dispatcher.py; smart_spatial_system/adaptive/providers.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_backend_telemetry.py`.
**ورودی/خروجی:** `record_transition(event) → None; record_assessment(metrics) → None`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** trace با run/goal/plan/attempt correlation؛ متریک queue wait، throughput، latency، false acceptance آزمون، abstain، repair و cost؛ log بدون raw secret؛ گزارش issue class به جای خطای عمومی فاقد علت، با جزئیات امن.
**پذیرش:** test_safe_trace_connects_claim_to_attempt_without_sensitive_payload: cardinality metric کنترل و خطا قابل ردیابی باشد.
**الزام‌ها:** R20.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_backend_telemetry.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## D09 — retention و cache معتبر

**فایل‌ها:** smart_spatial_system/adaptive/retention.py; smart_spatial_system/adaptive/cache.py; smart_spatial_system/adaptive/execution.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_retention_and_cache.py`.
**ورودی/خروجی:** `collect_garbage(policy, live_refs) → GCReport; cache_key(manifest_subset) → CacheKey`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** artifact TTL پیش‌فرض ۳۰ روز و pin صریح؛ active/live refs و writers قفل شوند؛ cache با data/method/plugin/goal hashes و ACL؛ cleanup بین contextها عبور نکند. quota اتمیک و orphan قابل بازیابی باشد.
**پذیرش:** test_gc_preserves_live_runs_and_cache_never_survives_acl_or_data_change: cache hit مجوز اجرای تازه محسوب نشود.
**الزام‌ها:** R17,R18,R15.

- [ ] تست پذیرش نام‌برده و سناریوی منفی متناظر را ابتدا بنویس؛ ورودی و خروجی مرجع مستقل باشند.
- [ ] `python -m pytest -q tests/test_retention_and_cache.py` را اجرا کن؛ شکست assertion مرتبط را ثبت کن؛ collection/import error، Red معتبر نیست.
- [ ] حداقل تغییر همین مسئولیت را پیاده کن؛ قراردادهای task قبلی را بدون migration تغییر نده.
- [ ] همان تست و regressionهای مصرف‌کنندگان را پاس کن؛ `ruff check .` اجرا و شواهد ثبت شود.
- [ ] بازبینی مستقل correctness و در تغییر مرز اعتماد security انجام؛ یافته‌ها رفع و اسناد همان دامنه به‌روز شود.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## gate خروج از بسته

- [x] D01–D09 و آزمون‌هایشان همراه regressionهای کامل پاس‌اند؛ suite نهایی **۲۹۷۰ passed، ۷ skipped، ۱۰ warnings** با PostgreSQL واقعی.
- [x] contract/schemaها مستند شدند؛ شواهد migration/fault، recovery، queue fairness و load در [گزارش M4](../../../evaluation/backend-intelligence/M4-progress.fa.md) ثبت شده است.
- [x] بازبینی مستقل correctness=`ACCEPT` و security=`APPROVED`؛ محدودیت‌های ACL میزبان و قیمت‌گذاری در گزارش آمده‌اند.
- [x] برنامهٔ مادر و status تجمعی با شواهد واقعی به‌روز شدند.

### دفتر نتیجه

| task | نتیجه | آزمون/مدرک |
|---|---|---|
| D01 | انجام شد | `tests/test_runtime_port_contract.py` |
| D02 | انجام شد | `tests/test_worker_lifecycle.py` |
| D03 | انجام شد | `tests/test_scheduler_fairness.py`, `tests/test_adaptive_dispatcher.py`; صف legacy/adaptive مشترک |
| D04 | انجام شد | `tests/test_storage_backend_parity.py`; PostgreSQL واقعی، migration rollback و worker dispatch |
| D05 | انجام شد | `tests/test_backend_authorization_matrix.py`, `tests/test_adaptive_api.py`; source/provider revoke و export ACL |
| D06 | انجام شد | `tests/test_backend_budgets.py`; token usage، قیمت نسخه‌دار، reserve و crash recovery |
| D07 | انجام شد | `tests/test_analysis_replay.py` |
| D08 | انجام شد | `tests/test_backend_telemetry.py` |
| D09 | انجام شد | `tests/test_retention_and_cache.py` |
