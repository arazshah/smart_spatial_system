# شواهد verification نسخهٔ محلی 0.9.0

تاریخ: ۲۰۲۶-۱۲-۱۵. محیط تست مجزا: `/tmp/sss-adaptive-venv`. دامنهٔ تکمیل‌شده: پیاده‌سازی محلی opt-in vector و ساخت بسته؛ نه استقرار، انتشار عمومی یا calibration واقعی مدل.

## نگاشت معیارهای طراحی به شواهد

نام فایل‌های زیر زیر `tests/` است. این شواهد آزمون پیاده‌سازی‌اند؛ اثبات نبود خطا در همهٔ ورودی‌ها نیستند.

| معیار | شواهد اصلی | حدود |
|---|---|---|
| A01 | test_adaptive_contracts، test_patch_cannot_relax_threshold_or_use_stale_revision، test_plan_patch_cannot_rebind_subject_to_a_different_layer | هدف و binding ثابت؛ user clarification revision جدا |
| A02 | test_library_drives_same_service_and_forwards_options، test_real_adaptive_http_run_executes_registered_plugin | هر دو همان سرویس؛ پروژهٔ میزبان هنوز باید wiring خود را تست کند |
| A03 | test_restart_does_not_reexecute_committed_step، test_embedded_plugin_failure_cannot_be_accepted، test_missing_or_corrupted_artifact_never_restores | مصرف فقط snapshot accepted |
| A04 | test_empty_filter_is_accepted_and_evidenced، test_hard_distance_check_rejects_unknown_crs_before_invocation | checks فنی/روش محدود دامنه؛ اعتبار علمی عمومی تضمین نیست |
| A05 | test_calibration_never_overrides_stale_or_failed_checks، test_initial_plan_cannot_ignore_explicit_predicate | مدل حق override hard check ندارد |
| A06 | test_empty_filter_is_accepted_and_evidenced، test_unknown_mandatory_requirement_never_becomes_satisfied | unknown حفظ می‌شود |
| A07 | test_transient_retry_is_durable_and_bounded، test_initial_planning_obeys_zero_model_call_budget، test_queue_time_counts_toward_durable_deadline | backoff و بودجه محدود؛ سقف پولی بدون estimator fail-closed |
| A08 | test_configured_decision_and_typed_planner_repair_a_rejected_step، test_injected_planner_initial_and_typed_repair_execute_real_plugin | repair واقعی با provider مصنوعی؛ نه benchmark مدل زنده |
| A09 | test_atomic_step_rollback_and_reopen، test_event_commit_fault_rolls_back_state_and_manifest، test_claim_requires_explicit_death_and_fences_old_owner | unknown attempt نیازمند reconciliation، نه replay خودکار |
| A10 | test_cancelled_run_never_executes، test_concurrent_tick_and_cancel_cannot_duplicate_invocation | توقف در مرز؛ plugin جاری فوراً kill نمی‌شود |
| A11 | test_store_restart_idempotency_scope_and_conflict | context-local |
| A12 | test_adaptive_denies_scope_spoofing_and_unknown_fields، test_adaptive_authorization_denies_before_submission، test_context_binding_size_verification_and_budget | IAM واقعی و source ACL در میزبان |
| A13 | test_malformed_safe، test_http_failures_redacted، test_legacy_calibration_string_remains_advisory، test_calibration_scope_matches_exact_task_model_schema_locale | ارزیابی زندهٔ مدل انجام نشده؛ auto-act پیش‌فرض فعال نیست |
| A14 | test_result_rejects_projection_of_unaccepted_outputs، test_partial_results_report_unmet_requirements_without_claiming_success، آزمون HTTP واقعی دانلود | projection هسته، دانلود JSON/GeoJSON؛ PDF جدید تضمین نشده |
| A15 | مجموعهٔ کامل pytest و نصب wheel خارج checkout | skippedها و هشدارها در log ثبت می‌شوند؛ محیط میزبان جداست |
| A16 | test_execution_port_reuses_registered_dag_capability، test_concurrent_tick_and_cancel_cannot_duplicate_invocation | adapter تک‌مرحله‌ای روی DagExecutor موجود |
| A17 | CalibrationProfile و fail-closed در تست provider | شرط rollout است؛ dataset واقعی، هزینه/زمان/threshold هنوز باید قبل از auto-act ارزیابی شود |
| A18 | test_active_adaptive_run_blocks_runtime_configuration_mutation، test_configuration_environment_drift_blocks_execution، baseline legacy | سقف فقط adaptive؛ مدیریت ظرفیت کل و جلوگیری از تغییر مستقیم خارجی برعهدهٔ میزبان |

## بازبینی مستقل و اصلاحات

- correctness: تغییر غیرمجاز dataset در patch و جابه‌جایی نقش فارسی کشف شد؛ lineage binding و regression اضافه شد. حالت انگلیسی for each/for every نیز با Red→Green اصلاح شد.
- security: context binding، ذخیرهٔ تشخیص retry بدون raw exception و quota متصل شدند؛ بازبینی محدود نهایی APPROVED و بدون blocker تازه بود.
- parser درخواست مرکب را در مسیر ساده بی‌صدا کوتاه نمی‌کند؛ library اصلاح واجد شرایط را دنبال می‌کند؛ configuration fingerprint از مرز مستقیم import پلاگین عبور نمی‌کند و env referenceها را هم پوشش می‌دهد.
- تست شبکهٔ پولی مدل، استقرار میزبان، audit وابستگی‌ها یا sandbox سیستم‌عامل در این تأیید ادعا نشده‌اند.

## نتایج نهایی

- مجموعهٔ نهایی: **2793 passed, 7 skipped, 10 warnings**، مدت 47.54 ثانیه؛ log: `/tmp/sss-adaptive-final-suite.log`.
- Ruff روی تمام کد و تست تغییرکرده: **All checks passed**. `git diff --check` نیز موفق بود.
- wheel در venv تازه `/tmp/sss-adaptive-wheel-venv` نصب شد؛ smoke از `/tmp` بدون PYTHONPATH اجرا و موفق شد: import نصب‌شده، auth، project، upload، preview، packaged config، legacy query، restart history و adaptive vector filter واقعی.
- smoke log: `/tmp/sss-adaptive-wheel-smoke.log`. تماس زندهٔ مدل در این آزمون وجود ندارد.
- wheel SHA-256: `cade9b76efb1a88de504c97d03adfcbed5d5acab120d496547e847ea0ca832df`.
- بسته: `dist/smart_spatial_system-0.9.0-py3-none-any.whl`. checksum فایل‌های نهایی در `dist/adaptive-0.9.0-SHA256SUMS.txt` نیز موجود است.
- هشدارهای تست از مسیر raster موجود و deprecation تست HTTP بودند؛ skipها به معنی پوشش کامل همهٔ محیط‌های اختیاری نیستند.
- commit، push، tag، انتشار عمومی و استقرار S3Geo انجام نشده است.


## بررسی مجدد برای انتشار

پس از نصب extras انتشار شامل MCP و H3: **2810 passed, 2 skipped, 9 warnings** در 59.14 ثانیه؛ log `/tmp/sss-release-pytest.log`. Ruff سراسری موفق؛ frontend: 62 unit tests، 4 browser tests، lint و build موفق؛ npm audit: صفر آسیب‌پذیری. بازبینی مستقل correctness نهایی ACCEPT بود. برای وضعیت نهایی انتشار، tag و workflow رسمی GitHub بررسی شود.
