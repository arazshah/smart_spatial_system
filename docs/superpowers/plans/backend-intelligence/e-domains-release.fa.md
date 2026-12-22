# برنامهٔ اجرایی بستهٔ E: گسترش دامنه، ارزیابی مدل و تحویل نهایی

> برای مجریان: پس از تأیید، از مهارت `superpowers:executing-plans` یا روش subagent-driven مجاز استفاده شود؛ اجرا task-by-task و با TDD است.

**هدف:** گسترش دامنه، ارزیابی مدل و تحویل نهایی.
**معماری:** قراردادهای مستقل از provider/transport بالای هستهٔ GIS موجود؛ مسیر legacy حفظ می‌شود.
**فناوری:** Python، FastAPI و ابزارهای موجود پروژه؛ فناوری‌های storage/worker فقط در بستهٔ D افزوده می‌شوند.
**مشخصات:** [سند الزام‌ها](../../specs/2026-12-15-backend-spatial-intelligence-completion.fa.md).

**وضعیت:** E01–E04 تکمیل و gate شده‌اند؛ E05–E07 به M6 منتقل‌اند. **وابستگی:** A تا D؛ شاخه‌های E01/E02 پس از قراردادهای B و D01 آغاز شدند. شواهد: [گزارش نهایی M5](../../evaluation/backend-intelligence/M5-progress.fa.md).

## قواعد مشترک و تمرکز بازبینی

تمام قیود مشخصات و برنامهٔ مادر لازم‌الاجرا هستند. بخش‌های E01–E04 در M5 پیاده و gate شده‌اند؛ مسیرهای E05–E07 هنوز پیشنهادی‌اند و اجرا نشده‌اند. نوع‌های تبادل در واژه‌نامهٔ مادر تعریف شده‌اند. هیچ helper تستی معیار موفقیت production را دور نمی‌زند. تغییر workspace سایر جلسات حفظ می‌شود.

پنج ورودی پرریسک: شرط مرکب/نفی فارسی؛ دادهٔ ناقص یا نسخهٔ تغییرکرده؛ هدف جدید همزمان با اجرا؛ worker/model قطع‌شده؛ داده/پاسخ مربوط به scope دیگر. تست هر مورد در task صاحب آن آمده است. آزمون‌های خطای storage، concurrency و side-effect با fixture ایزوله اجرا شوند.

## E01 — تحلیل شبکه‌ای در چرخهٔ مشترک

**فایل‌ها:** smart_spatial_system/adaptive/domain_adapters/network.py; plugins/network_routing.py; plugins/network_accessibility.py; orchestrator/planning/op_catalog.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_adaptive_network_analysis.py`.
**ورودی/خروجی:** `register_network_methods(catalog) → None; validate_network_result(context) → Assessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** reuse find_shortest_path/service_area موجود؛ graph version/cost unit/direction/connectivity/snapping و محدودیت mode بررسی شوند؛ زمان سفر فقط با cost زمانی معتبر؛ نبود راه با نبود داده یکی نشود.
**پذیرش:** test_directly_near_but_network_far_and_disconnected_are_distinguished: graph fixture مرجع مسیر/زمان مستقل داشته باشد.
**الزام‌ها:** R21,R07.

- [x] تست پذیرش نام‌برده و سناریوی منفی متناظر نوشته شد؛ ورودی و خروجی مرجع مستقل‌اند.
- [x] آزمون‌های شبکه و regressionهای routing اجرا شدند.
- [x] پیاده‌سازی انجام شد؛ قراردادهای قبلی حفظ شدند.
- [x] آزمون‌های متمرکز، suite کامل، `ruff check .` و diff-check سبز شدند.
- [x] بازبینی correctness=`ACCEPT` و security=`APPROVED`؛ یافته‌ها رفع و شواهد ثبت شدند.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E02 — تحلیل علمی رستری در چرخهٔ مشترک

**فایل‌ها:** smart_spatial_system/adaptive/domain_adapters/raster.py; smart_spatial_system/application/services/scientific_workflow.py; smart_spatial_system/application/services/scientific_remote_sensing.py; smart_spatial_system/application/services/scientific_requirements.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_adaptive_scientific_raster.py`.
**ورودی/خروجی:** `register_raster_methods(catalog) → None; validate_raster_result(context) → Assessment`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** reuse سرویس علمی و پلاگین‌ها؛ band provenance/units/nodata/cloud/temporal alignment و resolution/resampling بررسی شوند؛ NDVI/NDMI/statistics شروع integration و ادعاهای علمی فراتر unsupported صریح بمانند.
**پذیرش:** test_nodata_cloud_and_wrong_band_mapping_cannot_produce_certified_index: raster و vector تحت goal/coverage/result مشترک باشند.
**الزام‌ها:** R22,R14.

- [x] تست پذیرش نام‌برده و سناریوهای منفی نوشته شدند؛ nodata صفر و count پیکسلی واقعی نیز پوشش داده شد.
- [x] آزمون‌های رستر علمی و regressionهای مصرف‌کنندگان اجرا شدند.
- [x] پیاده‌سازی انجام شد؛ provenance و عدم قطعیت حفظ شدند.
- [x] آزمون‌های متمرکز، suite کامل، `ruff check .` و diff-check سبز شدند.
- [x] بازبینی correctness=`ACCEPT` و security=`APPROVED`؛ یافته‌ها رفع و شواهد ثبت شدند.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E03 — قرارداد آثار جانبی و export

**فایل‌ها:** smart_spatial_system/adaptive/effects.py; smart_spatial_system/adaptive/authorization.py; smart_spatial_system/adaptive/controller.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_controlled_side_effects.py`.
**ورودی/خروجی:** `prepare_effect(intent, authorization) → EffectToken; reconcile_effect(token) → EffectStatus`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** اول export به فضای خصوصی خود سامانه؛ هر effect دارای idempotency key/intent/outbox/receipt باشد؛ SQL نوشتنی و مقصد خارجی پیش‌فرض غیرفعال بمانند و با policy جدا فعال شوند. exactly-once عمومی ادعا نشود؛ قابلیت unsupported شفاف.
**پذیرش:** test_crash_after_effect_before_receipt_requires_reconciliation_not_replay: double export/نوشتن خارجی نامجاز رخ ندهد.
**الزام‌ها:** R19.

- [x] تست crash/replay و سناریوهای منفی authorization ابتدا نوشته شدند.
- [x] آزمون‌های focused و storage parity اجرا شدند.
- [x] intent، claim پایدار، receipt و reconciliation محدود به artifact پذیرفته‌شده پیاده شدند.
- [x] آزمون‌های متمرکز، suite کامل، `ruff check .` و diff-check سبز شدند.
- [x] بازبینی correctness و security انجام و blockerها بسته شدند.
- [ ] فقط فایل‌های همین task را commit کن؛ gate خروج از بسته را بررسی کن. push/merge/publication خودکار جزو این checklist نیست.

## E04 — سازگاری application service و API

**فایل‌ها:** smart_spatial_system/adaptive/application.py; smart_spatial_system/adaptive/library.py; api/routers/analysis_runs.py; api/host_integration.py; s3geo/__init__.py; smart_spatial_system/application/services/query_execution_service.py. فایل موجود اصلاح و فایل ناموجود ایجاد خواهد شد؛ فایل تست: `tests/test_backend_compatibility_contracts.py`.
**ورودی/خروجی:** `AnalysisApplication.submit(request, scope) → RunView; result(run_ref) → ResultEnvelope`؛ مصرف از taskهای پیش‌نیاز مطابق برنامهٔ مادر.
**رفتار و تصمیم اجرایی:** library/HTTP/MCP از facade مشترک در حالت جدید؛ legacy adapter با رفتار پیش‌فرض محفوظ. OpenAPI، errors typed، polling/cursor و schema_version مستند؛ هیچ UI ساخته نشود.
**پذیرش:** test_same_request_across_api_and_library_has_same_problem_and_acceptance: احراز هویت transport دور زده نشود و baseline قدیمی پاس بماند.
**الزام‌ها:** R24,R02.

- [x] تست سازگاری و سناریوهای authorization پیش از تثبیت قرارداد اضافه شدند.
- [x] API/library/MCP و رفتار legacy آزموده شدند.
- [x] facade مشترک با authorization پیش‌فرض و delegation محدود پیاده شد؛ خروجی legacy حفظ شد.
- [x] آزمون‌های متمرکز، suite کامل، `ruff check .` و diff-check سبز شدند.
- [x] بازبینی correctness و security انجام و blockerها بسته شدند.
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

## E07 — تحویل، rollout کنترل‌شده و facade عمومی S3Geo

**مشخصات API:** [قرارداد public API سَری S3Geo](../../specs/s3geo-public-api.fa.md).
**فایل‌ها:** `s3geo/` public facade و namespaceها؛ `tests/test_s3geo_public_api.py`; `docs/S3GEO_PUBLIC_API.md`; `docs/handoffs/backend-intelligence/operator-guide.fa.md`; `docs/handoffs/backend-intelligence/s3geo-integration.fa.md`; `docs/handoffs/backend-intelligence/release-evidence.fa.md`; `tests/test_release_manifest_completeness.py`.
**ورودی/خروجی:** `ReleaseManifest / OperatorChecklist / HostAcceptanceMatrix / stable s3geo import surface`.
**رفتار و تصمیم اجرایی:** rollout در shadow، سپس scope محدود، سپس auto-act فقط در scope کالیبره؛ feature flag، kill switch و rollback. ریشهٔ `s3geo` exportهای پایدار orchestration/planning را re-export می‌کند؛ adaptive/storage namespaceهای مشخص دارند؛ pluginها با registry پویا resolve می‌شوند. private internals و تمام plugin functionها flat export نمی‌شوند. وضعیت نصب/فعال‌سازی/انتشار/استقرار جدا ثبت شود؛ merge/PyPI/deploy فقط با مجوز مستقل همان زمان.
**پذیرش:** تست handoff limits/rollback، ماتریس پذیرش برای هر release target با شواهد ارجاع‌پذیر، و تست جامع public API S3Geo؛ هیچ قابلیت اجرا‌نشده در تحویل فعال اعلام نشود. E07 و M6 فقط وقتی بسته می‌شوند که تمام targetهای لازم verified باشند، rollback/kill switch در هدف واقعی آزموده شوند و attestation مورداعتماد موجود باشد.
**الزام‌ها:** R24,R23.

- [ ] ابتدا آزمون‌های public import, identity, `__all__`, namespace و wheel contract را بنویس و Red معتبر را ببین.
- [ ] آزمون‌های `tests/test_s3geo_public_api.py` و `tests/test_release_manifest_completeness.py` را اجرا کن؛ collection/import error Red معتبر نیست.
- [ ] facade و handoff را مطابق مشخصات پیاده کن؛ قراردادهای legacy را حفظ کن.
- [ ] suite و Ruff را سبز کن و wheel را بیرون checkout نصب/import کن.
- [ ] بازبینی correctness و security انجام و یافته‌ها را رفع کن.
- [ ] ماتریس میزبان، feature flag، kill switch و rollback را با شواهد واقعی ببند؛ هر target بدون میزبان/شواهد واقعی blocked می‌ماند و gate را باز نگه می‌دارد. push/merge/publication خودکار جزو این checklist نیست.
- [ ] wheel و import facade را بیرون checkout تأیید و نتیجه را در manifest و دفتر M6 ثبت کن.

## gate خروج از بسته

- [x] E01–E04 و آزمون‌هایشان همراه regressionهای دامنه پاس‌اند.
- [x] contract/schema جدید مستند و شواهد coverage/fault injection ثبت شده است.
- [x] بازبین correctness و امنیت blocker باز ندارند؛ E05–E07 خارج از M5 باقی‌اند.
- [x] برنامهٔ مادر و گزارش M5 با شواهد اجرا به‌روز شدند.
