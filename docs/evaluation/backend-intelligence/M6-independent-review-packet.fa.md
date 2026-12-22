# بستهٔ بازبینی مستقل M6 / E05–E07

**وضعیت:** آمادهٔ ارجاع؛ تأیید مستقل هنوز انجام نشده و gate باز است.

## دامنه و قواعد بازبینی

بازبین باید تصمیم‌گیری، پیش‌شرط‌های قطعی GIS و مجوزها، صحت محاسبات، مرزهای provider، سقف هزینه، هم‌زمانی و جداسازی context، پایداری API کتابخانه، wheel/Docker و اعتبار ارزیابی E05 را بررسی کند. خودبازبینی تیم پیاده‌سازی تأیید مستقل محسوب نمی‌شود.

هیچ ارزیاب نباید v4 holdout را برای تنظیم استفاده کند. v4 تاریخی و دست‌نخورده است. برای ارزیابی نهایی بعدی باید holdout تازه، برچسب مستقل، manifest و hash منجمد، مدل/پرامپت/threshold ثبت‌شده و Ledger تجمعی هزینهٔ کمتر از ۱ دلار ارائه شود. تا احراز همهٔ این شروط Auto-act خاموش می‌ماند.

## معیارهای پذیرش

1. **E05:** تعریف معیارها مطابق قرارداد؛ حداقل نمونهٔ هر زبان و سناریوهای دامنه‌ای کافی؛ بدون نشت داده؛ آمار و بازهٔ اطمینان فارسی/انگلیسی؛ تفکیک خام، calibration، threshold و تصمیم نهایی policy؛ سقف تجمعی ۱ دلار؛ FAR/precision/recall/coverage/abstention مطابق معیار منجمد؛ Auto-act خاموش تا پذیرش.
2. **E06:** suite و fault campaign روی image بازتولیدشدنی با ۲ CPU و ۴ GiB؛ workload بزرگ GIS و ۲۰ context انتها‌به‌انتها؛ صحت جداسازی، latencyهای P50/P95/P99، throughput، RSS/CPU، خطا و recovery ثبت‌شده؛ skippedها دلیل صریح داشته باشند.
3. **S3Geo:** ماتریس قابلیت در برابر facade/namespace/registry؛ رفتار واقعی گروه‌ها روی wheel نصب مستقل؛ optional dependency، lazy import، compatibility و خطاهای نبود extra؛ مستندات و مثال‌ها از بیرون checkout اجرا شوند.
4. **E07:** تست کامل پس از آخرین تغییر، wheel تازه و نصب مستقل، image تازه، runbook و host acceptance matrix؛ review مستقل؛ Production/Staging و attestation واقعی تا فراهم شدن میزبان Blocked می‌مانند.

## نقاط مهم معماری

- `smart_spatial_system/adaptive/decision_policy.py`, `controller.py`, `authorization.py`, `execution.py`: مدل نمی‌تواند مجوز یا پیش‌شرط قطعی را به‌تنهایی اعطا کند؛ بررسی کنید هیچ مسیر PROCEED مدل bypass ایجاد نکند.
- `smart_spatial_system/adaptive/providers.py`: قرارداد provider، محدودکردن state و دادهٔ نامطمئن؛ رد payload خام حساس را تأیید کنید.
- `smart_spatial_system/adaptive/evaluation_budget.py` و `scripts/evaluate_jev_m6.py`: reservation پیش از شبکه، ثبت خطای مبهم به‌عنوان exposure، cap تجمعی و hash نسخه‌ها.
- `s3geo/` و `orchestrator/`: API facade، lazy namespace، registry پویا؛ شمار export را با شمار قابلیت اشتباه نگیرید.
- `Dockerfile`, `docker-compose.m6-local.yml`, `api/`: health، محدودیت منابع و چرخهٔ عمر فرآیند.

## فایل‌های شواهد اصلی

- مشخصات/برنامه: `docs/superpowers/specs/2026-12-15-backend-spatial-intelligence-completion.fa.md`، `docs/superpowers/plans/2026-12-15-backend-spatial-intelligence-completion.fa.md` و `docs/superpowers/plans/backend-intelligence/e-domains-release.fa.md`.
- وضعیت و اجرا: `docs/evaluation/backend-intelligence/M6-progress.fa.md`, `M6-runtime-evidence.json`, `M6-runtime-container-v2.json`, `M6-runtime-load.json`.
- E05 تاریخی و فعلی: `M6-fresh-v4-holdout.json` فقط تاریخی؛ خروجی‌های `M6-v5-*` برای dev/calibration/tuning؛ manifestها در `tests/fixtures/backend_intelligence/`.
- S3Geo: `docs/S3GEO_PUBLIC_API.md`, `docs/superpowers/specs/s3geo-public-api.fa.md`, `tests/test_s3geo_public_api.py`.
- سرور/ops: `docs/handoffs/backend-intelligence/server-prerequisites-deployment.fa.md`, `operator-guide.fa.md`, `host-acceptance-matrix.fa.md`.

## Snapshot آماده برای شروع Reviewer

### الحاقیهٔ شواهد ۲۰۲۶-۱۲-۲۲

### وضعیت Staging پس از ارائهٔ DSN

- احراز هویت ابتدا رد شد؛ پس از اصلاح credential، اتصال موفق شد. از مسیر عمومی Wheel v9 و S3Geo registry، fetch فقط‌خواندنی از `public.osm_places` با شرط هندسهٔ غیرتهی یک feature با CRS=`EPSG:4326` برگرداند؛ هیچ نوشتن یا تغییر schema صورت نگرفت. جزئیات در `M6-staging-access-check.json` است.
- `POSTGIS_TEST_EXPECTED_SRID=4326` پس از اصلاح مالک با لایهٔ آزمایش‌شده تطبیق دارد؛ SRIDهای spatial دیگر مشاهده‌شده شامل 32638 هستند.
- پذیرش API خود Staging هنوز قابل اجرا نیست چون `M6_STAGING_BASE_URL`، token، release IDs، resource limits و rollback method در `.env` خالی‌اند. مسئول rollback به‌صورت `project_owner` ثبت شده است.


- Jev زنده در Policy Engine با ورودی خارج از Holdout v6 اجرا شد؛ transport واقعی پاسخ `jev-1.14.0` داد. انتخاب خام `ABSTAIN`، نتیجهٔ runtime مورد انتظار/واقعی `waiting_for_input`، `patch_count=0`؛ Auto-act خاموش.
- رزرو پیش از تماس `$0.000066836` و هزینهٔ ثبت‌شده `$0.000031713`؛ upper-bound تجمعی `$0.050719751`، مانده `$0.949280249`.
- مسیر PostGIS از Wheel v9 با یک container محلی PostGIS پاس شد: registry عمومی S3Geo، query واقعی، فیلتر و خروجی GeoJSON/CRS درست. این را به‌عنوان local evidence بررسی کنید، نه host acceptance.
- Reviewer مستقل هنوز تعیین نشده؛ در ابزار همکاری فقط عامل اصلی حاضر است. بسته برای reviewer بیرونی آماده است و خودبازبینی به‌عنوان تأیید مستقل ثبت نشده.
- نسخهٔ Freeze v6، reference labels و thresholdها دست‌نخورده‌اند و Holdout v6 دوباره اجرا نشده است.

- Freeze v6: `docs/evaluation/backend-intelligence/M6-E05-frozen-config-v6.json`, SHA-256=`71a45b052aee041b2cde97f7a155244066fe9e353363f8d57078d27df1ae5058`.
- Dataset manifest v6: `tests/fixtures/backend_intelligence/m6-e05-v6-final.json`; whole-manifest SHA-256 پس از افزودن Holdout=`0054eea32fe1668a4a6ca29a52250f44411a55877719832e542f32500cfbc0e3`; Tuning split SHA-256=`6a5531adcdcad07372f916d4d013cc43705c8d1cd43b57cdc2c270c01e43525f`; Holdout/reference-label SHA-256=`1b68651e75c94d9a1bfe1ec9b10b191dee95dc42c1f54d18f2b1138c184a6bb5`.
- برچسب‌های مرجع: رکوردهای `cases` همان manifest فوق با `expected_action`; hash split بالا قبل از اجرا در Freeze ثبت شده. Reviewer باید برچسب‌گذاری را از prompt/model جداگانه ممیزی کند و برای tuning از Holdout استفاده نکند.
- خروجی یک‌باره Holdout: `M6-v6-holdout-final.json`. معیار انگلیسی طبق Freeze: حداقل 120 نمونه و صفر FA پاس؛ Recall حد عددی ندارد و observed=0.95. تصمیم runtime policy provider benchmark را جایگزین نمی‌کند.
- Wheel v9: the v0.9.0 wheel built for this verification, SHA-256=`80dc194fee8f5fe650d792f5ebdcde5840089880049f38503d9aca5f2352bd64`. نصب مستقل: an independent temporary venv outside the checkout. آزمون رفتاری از بیرون checkout: run `scripts/verify_s3geo_wheel.py` with the isolated environment Python and a working directory outside the checkout (23 گروه؛ شامل AnalysisApplication مجازشده).
- regression cache: `tests/test_s3geo_public_api.py`; QGIS bridge fix: `qgis_plugin/s3geo_processing/chat/mcp_bridge.py`; QGIS test command با QGIS سیستم: `PYTHONPATH="$PWD/.venv/lib/python3.12/site-packages" /usr/bin/python3 -m pytest -q tests/test_qgis_chat_in_qgis.py` (5 passed).
- Wheel v9 extras: an independent temporary venv with optional extras, نصب `[postgis,raster,pdf,mcp,h3]`؛ H3/raster/PDF و MCP stdio (82 tools) پاس شدند و psycopg driver بدون server واقعی تست شد.
- machine-readable Wheel/extras/ParsPack evidence: `docs/evaluation/backend-intelligence/M6-s3geo-wheel-v9-behavior.json`.
- بازبین باید آخرین source را از workspace بررسی و hash Wheel را مستقل بازتولید کند. Wheel v9 پس از fix principal propagation ساخته شد.
- Policy E2E fixture: `tests/test_adaptive_integration.py::test_injected_planner_initial_and_typed_repair_execute_real_plugin`; انتظار/مشاهدهٔ نهایی `waiting_for_input`, `patch_count=0` در confidence `0.4 < 0.9`. این آزمون runtime policy است؛ provider fixture آن را به ارزیابی زندهٔ Jev تبدیل نمی‌کند.

## بازتولید آزمون

در checkout تمیز و Python 3.11:

```bash
python -m pip install -e '.[dev]'
python -m pytest -q
ruff check .
docker compose -f docker-compose.m6-local.yml build
docker compose -f docker-compose.m6-local.yml up -d
curl --fail http://127.0.0.1:8000/health
docker compose -f docker-compose.m6-local.yml down
python -m build --wheel
review_venv="$(mktemp -d)"
python -m venv "$review_venv"
"$review_venv/bin/pip" install dist/*.whl
```

آزمون Jev واقعی هزینه‌بر است؛ پیش از اجرای آن، هویت مدل، hash پرامپت/داده، Ledger تجمعی، سقف و مانده را بررسی کنید. از اجرای holdout برای خطایابی یا tuning خودداری کنید.

## موارد شناخته‌شده و محدودیت ادعا

- خروجی Development v5 ساختاریافته افزایش Recall نشان می‌دهد، اما یک false acceptance انگلیسی و نمونهٔ محدود دارد؛ مدرک قبولی نیست.
- نتایج provider-level به‌تنهایی نتیجهٔ Backend Policy Engine نیستند.
- میزبان Production/Staging، امضای مورداعتماد و تأیید reviewer مستقل فراهم نشده‌اند.
- suite Docker نهایی 3078 pass/4 skip داشت: دو QGIS (`qgis.core` در image موجود نیست؛ معادل host QGIS 5/5 پاس) و دو PostgreSQL (`POSTGRES_TEST_DSN` تعریف نشده؛ parity 7/7 با DB محلی جداگانه پاس). Health همان image `status=ok` بود.
- S3Geo smoke test شکاف‌های صریح دارد: provider-backed `query` زنده هنوز آزموده نشده و پذیرش PostGIS در میزبان مقصد موجود نیست. آزمون PostGIS محلی جداگانه با Wheel v9 پاس است؛ canary واقعی ParsPack S3 نیز put/get/hash/delete پاس شد.
- Wheel v9 با `[postgis,raster,pdf,mcp,h3]` نصب شد؛ H3/raster/PDF واقعی و MCP stdio (82 tools) پاس شدند. آزمون PostGIS محلی روی container ایزوله هم در `M6-s3geo-wheel-v9-behavior.json` ثبت شده است.

## فرم نتیجهٔ بازبین

بازبین باید commit/hash کد بررسی‌شده، محیط و فرمان اجرا، یافته‌ها با شدت و مسیر فایل، معیارهای Pass/Fail/Blocked، و امضای/شناسهٔ قابل راستی‌آزمایی را ثبت کند. تا آن زمان این بسته فقط **آماده** است، نه تأییدشده.
