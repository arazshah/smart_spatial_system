# شواهد v6 برای E05، E06 و S3Geo

**وضعیت فعلی: منتظر اقدام بیرونی؛ E05، E07 و M6 تکمیل نشده‌اند. مسیر Reviewer برای E05 و آماده‌سازی Staging برای E07 مستقل هستند.**

## الحاقیهٔ پذیرش محلی برنامه

- روی سیستم کاربر، Compose محلی با image موجود بالا آمد؛ `/health`=200/ok و endpointهای OpenAPI و connectors هر دو 200 دادند. limit واقعی دو CPU، ۴ GiB RAM و ۲۵۶ PID تأیید شد.
- توقف graceful با exit code صفر و restart تا health=`healthy` پاس شد؛ volume حفظ شد و کانتینر در پایان خاموش شد.
- این فقط شواهد محلی است و به‌جای Staging/Production حساب نمی‌شود. گزارش ساخت‌یافته: `M6-local-docker-acceptance.json`.

## الحاقیهٔ پس از Freeze — اجرای زندهٔ Policy Engine و PostGIS محلی

- Holdout v6 تکرار نشد؛ Freeze، برچسب‌ها و thresholdهای فارسی ۰٫۵۵ و انگلیسی ۰٫۴۵ تغییر نکردند.
- یک ورودی مستقل از Holdout از مسیر واقعی `JevDecisionProvider → JevHTTPTransport → FarsiRouter` در Policy Engine اجرا شد. پاسخ transport مدل `jev-1.14.0` را گزارش کرد؛ انتخاب خام `ABSTAIN` با احتمال ۰٫۵۶ و threshold عملیاتی همان harness برابر ۰٫۹ بود؛ trusted calibration profile وجود نداشت.
- سناریوی از پیش تعیین‌شده یک failure در اجرای plugin داشت؛ خروجی نهایی مورد انتظار `waiting_for_input` با `patch_count=0` بود. نتیجهٔ واقعی نیز `waiting_for_input`، `patch_count=0` و بدون اجرای patch دوم شد. این شاهد یک آزمون runtime است و به‌عنوان معیار تازه یا benchmark کیفیت Holdout استفاده نمی‌شود؛ `Auto-act` خاموش ماند.
- پیش از HTTP، رزرو سراسری با ledger پایدار انجام شد: سقف exposure درخواست `$0.000066836`، مصرف ثبت‌شدهٔ ورودی ۱۰۲۳ token و `$0.000031713`. exposure ledger کمپین پس از درخواست `$0.025966840` است؛ با prior ثبت‌شدهٔ `$0.024752911`، upper bound تجمعی `$0.050719751` از `$1.00` و ماندهٔ محافظه‌کارانه `$0.949280249` است. نرخ `$0.031/M input` و `$0.00/M output` در صفحهٔ فعلی [مدل Jev 1.14 فارسی‌روتر](https://farsirouter.ir/models/jev-1.14) تأیید شد.
- با Wheel v9 و extra مربوط به PostGIS، یک container موقت `postgis/postgis:16-3.5-alpine` فقط روی loopback اجرا شد. مسیر عمومی `s3geo.orchestrator.CapabilityRegistry → fetch_postgis_layer` یک رکورد فیلترشده را با geometry و CRS=`EPSG:4326` برگرداند؛ `where_applied=true` بود. کانتینر بعد از آزمون متوقف شد. این آزمون محلی است و پذیرش Staging/Production محسوب نمی‌شود.
- PostGIS: علاوه بر Docker محلی، اتصال read-only به PostGIS اعلام‌شدهٔ Staging و fetch واقعی از مسیر Wheel/S3Geo با `POSTGIS_TEST_EXPECTED_SRID=4326` پاس شد. یک feature از `public.osm_places` با فیلتر هندسهٔ غیرتهی خوانده شد؛ هیچ نوشتن/تغییر schema انجام نشد. پذیرش کامل برنامه روی Staging، rollback/kill switch و attestation release **هنوز باز** هستند. Reviewer مستقل در این اجرا تعیین نشده است.
- JSON بازتولیدپذیر اجرای live Policy Engine: `M6-live-jev-policy-e2e.json`.

تاریخ اجرا: 2026-12-22 (Asia/Tehran). این گزارش نتیجه‌های ثبت‌شده را جمع می‌کند؛ تأیید مستقل و میزبانی واقعی انجام نشده است.

## E05 / Holdout

- Freeze: `M6-E05-frozen-config-v6.json`, SHA-256 خود freeze: `71a45b052aee041b2cde97f7a155244066fe9e353363f8d57078d27df1ae5058`.
- Hash کل manifest قبل از Holdout: `b0ff753ee700485b960928d88fc34cc02a1315c0a8237b148812506537d8497e`.
- Hash کل manifest پس از افزودن Holdout: `0054eea32fe1668a4a6ca29a52250f44411a55877719832e542f32500cfbc0e3`.
- Tuning hash قبل/بعد: `6a5531adcdcad07372f916d4d013cc43705c8d1cd43b57cdc2c270c01e43525f` (ثابت).
- Holdout hash: `1b68651e75c94d9a1bfe1ec9b10b191dee95dc42c1f54d18f2b1138c184a6bb5`; label SHA در freeze ثبت شده است. v4 استفاده یا تغییر داده نشد.
- مدل `jev-1.14`, prompt hash `c22646530c8ff44aaf257d08a7be8321d77de48033e853aa6882de5113f7b946`; threshold فارسی 0.55 و انگلیسی 0.45. Holdout یک‌بار اجرا شد.
- فارسی: 120/120 درست، FA=0، precision 1.00 (Wilson95% 0.912–1.00)، recall 1.00، coverage 1.00، abstention 0.
- انگلیسی: 118/120 درست، FA=0، precision 1.00 (Wilson95% 0.908–1.00)، recall 0.95 (Wilson95% 0.835–0.986)، coverage 0.9917، abstention 0.0083. یک خطای غیر PROCEED باقی ماند.
- تطبیق دقیق با Freeze انگلیسی: **پاس** طبق معیار ثبت‌شده. Freeze حداقل 120 نمونه و صفر False Acceptance را شرط کرده؛ برای Recall حد عددی تعیین نکرده و coverage/abstention را گزارش‌پذیر دانسته و رد blanket abstention را منع کرده است. Recall مشاهده‌شده 0.95 است و گزارش می‌شود؛ شرط عددی جدیدی از آن ساخته نشده است.
- این اعداد روی benchmark ساخته‌شده/curated به‌دست آمده‌اند. attestation مستقل برچسب‌ها موجود نیست و نتایج provider-level هستند؛ خروجی نهایی runtime/policy از این benchmark استنتاج نشده است.
- Ledger فعلی: 1080 settled به مبلغ $0.025001252 و 20 reservation نامطمئن به مبلغ $0.000933875؛ به‌علاوه prior ثابت $0.024752911. سقف تجمعی upper bound فعلی حدود $0.050688038 از $1 است. reservation نامطمئن به‌عنوان هزینه نگه داشته شد.
- Auto-act خاموش است؛ profile قابل‌اعتماد پذیرفته نشده است.

## Policy Engine / تصمیم سرتاسری

- مستقل از Holdout، مجموعهٔ تصمیم و runtime با این فرمان اجرا شد: `.venv/bin/pytest -q tests/test_next_action_policy.py tests/test_adaptive_execution.py tests/test_adaptive_integration.py tests/test_adaptive_runtime_completion.py`؛ نتیجهٔ ثبت‌شده **31 passed** در اجرا و سپس با regression cache **46 passed** برای مجموعهٔ گسترده‌تر S3Geo+policy/runtime.
- آزمون انتها‌به‌انتها `tests/test_adaptive_integration.py::test_injected_planner_initial_and_typed_repair_execute_real_plugin` درخواست را از service، ارزیابی، فراخوانی fixture provider و Policy Engine عبور داد. خروجی نهایی واقعی run برابر `waiting_for_input` و `patch_count=0` بود؛ انتظار test همین است چون پیشنهاد `PATCH_PLAN` confidence=`0.4` پایین‌تر از threshold=`0.9` است. این آزمون، Holdout را مصرف نمی‌کند.
- ماتریس قطعی: failure مجوز → `STOP`؛ خطای قابل‌ترمیم → `PATCH`; ابهام و هر تلاش مدل برای `PROCEED`/`RUN` روی عملیات ارزیابی‌نشده → `ASK_USER`. تست `test_model_cannot_authorize_proceed_or_partial_for_unassessed_operation` و تست‌های متناظر policy این خروجی‌ها را assertion می‌کنند.
- محدودیت: مسیر provider انتها‌به‌انتها با transport fixture کنترل‌شده اجرا شده، نه درخواست جدید به Jev؛ بنابراین این شاهد صحت policy/runtime است و مدرک عملکرد زندهٔ مدل محسوب نمی‌شود.

## E06 / Docker و skipped

- Image پس از آخرین تغییرات با `docker-compose -f docker-compose.m6-local.yml build` دوباره ساخته شد؛ image ID برابر `sha256:720577569a93f0d63af2620150e7aba6ac93e3d6ee5c7bbcf64daa04445e93b3` است.
- suite کامل داخل image نهایی پس از principal propagation: **3078 passed, 4 skipped, 34 warnings** در 283.93 ثانیه.
- `/health` در همان image نهایی `status=ok` داد؛ سرویس پس از بررسی پایین آورده شد.
- دو تست PostgreSQL از suite کامل به‌علت نبود DSN skip شدند؛ بعد از آن، PostgreSQL محلی تازه با `sslmode=disable` روی loopback بالا آمد و **7/7** تست `tests/test_storage_backend_parity.py` روی source فعلی پاس شد. اجرای suite کامل Docker همچنان 2 skip PostgreSQL دارد چون به‌طور پیش‌فرض DSN تنظیم نیست.
- علت دو خطای QGIS MCP bridge پیدا و اصلاح شد: bridge، مسیر checkout را به‌عنوان `PYTHONPATH` انتخاب می‌کرد و subprocess از checkout اجرا می‌شد، درحالی‌که `mcp`/`anyio` در site-packages محیط دیگری نصب بودند. اکنون مسیر نصب MCP مقدم است و ریشهٔ کد نیز صریح افزوده می‌شود. اجرای مجدد suite واقعی QGIS: **5 passed** (شامل دو تست E2E قبلاً خطادار). اجرای مستقیم MCP server با محیط انتخاب‌شده نیز موفق است.
- وضعیت چهار skip اجرای کامل Docker به‌تفکیک: دو تست QGIS به‌علت نبود `qgis.core` در image اجرا نشدند؛ پس از اصلاح bridge، معادل‌های واقعی آن‌ها روی QGIS میزبان اجرا شدند و 5/5 تست این فایل پاس شد. دو تست PostgreSQL در suite کامل به‌علت نبود `POSTGRES_TEST_DSN` skip شدند؛ بعداً با PostgreSQL محلی و loopback، 7/7 parity test هم روی میزبان و هم در image با host networking پاس شدند. این نتایج، شمار skip خود suite Docker را تغییر نمی‌دهد.
- `/health` واقعی در کانتینر `status=ok` داد. کانتینرها و PostgreSQL آزمایشی پس از تست خاموش شدند.
- محدودیت suite کانتینر همان compose محلی 2 CPU / 4 GiB است؛ شواهد workload قبلی و 20-context در `M6-runtime-container-v2.json` و `M6-runtime-load.json` ثبت شده‌اند، host capacity را ثابت نمی‌کنند.

## S3Geo / wheel

- نقص `ScopedCache()` پیش‌فرض در آزمون Wheel v7 پیدا شد: cache در `:memory:` جدول را بین اتصال‌های مستقل نگه نمی‌داشت. با temporary SQLite file اصلاح شد و regression test `test_s3geo_scoped_cache_default_memory_store_round_trips_public_artifact` افزوده شد؛ فایل S3Geo: `tests/test_s3geo_public_api.py`، نتیجه 15 passed.
- Wheel تازه پس از اصلاح cache و principal propagation: the v0.9.0 wheel built for this verification, SHA-256 `80dc194fee8f5fe650d792f5ebdcde5840089880049f38503d9aca5f2352bd64`. خارج checkout در an independent temporary venv outside the checkout نصب شد.
- آزمون رفتاری Wheel با `scripts/verify_s3geo_wheel.py`: **23 گروه پاس**؛ علاوه بر گروه‌های قبلی، `AnalysisApplication` با principal/scope واقعی و اجرای filter تا گرفتن نتیجه هم پاس شد. خروجی مسیر `s3geo` را از the installed S3Geo module inside the independent venv تأیید کرد؛ خروجی machine-readable در `M6-s3geo-wheel-v9-behavior.json` است.
- آزمون S3 واقعی ParsPack با Wheel v9 API و تنظیمات `.env`: canary یکتا، `put → get → SHA-256 verify → delete` همگی پاس شدند؛ شیء canary حذف شد. هیچ credential یا کلید شیء در گزارش ثبت نشده است.
- شکاف‌های صریح S3Geo پس از اجرای extras: اتصال موفق به PostGIS واقعی باقی است. query با provider زنده اجرا نشده؛ مورد آزمایش از `StaticLLMClient` استفاده می‌کند و benchmark مدل نیست. بنابراین جامعیت کامل همهٔ رفتارهای عمومی هنوز اثبات نشده است.
- نصب Wheel v9 با `[postgis,raster,pdf,mcp,h3]` در an independent temporary venv with optional extras انجام شد. آزمون مثبت: H3 یک cell؛ rasterio یک GeoTIFF واقعی ۲×۲؛ WeasyPrint PDF با 9694 بایت؛ psycopg import و تلاش loopback به port بسته با خطای اتصال (بدون DB واقعی)؛ MCP stdio server با 82 ابزار.

## وضعیت Gate

- E05: Holdout طبق معیار Freeze پاس است (انگلیسی هم پاس؛ Recall حد عددی ندارد) و یک اجرای live Jev در Policy Engine با ورودی مستقل از Holdout، انتظار نهایی `waiting_for_input`، `patch_count=0` و هزینهٔ رزروشده/تسویه‌شده ثبت شده است. E05 هنوز به‌دلیل تأیید مستقل برچسب‌ها/شواهد و reviewer مستقل باز است.
- E06: image تازه ساخته، health ok و suite کامل 3078 pass / 4 skipped شده؛ دو QGIS skip به‌دلیل نبود QGIS در image هستند و suite واقعی QGIS روی میزبان 5/5 پاس شد؛ دو PostgreSQL skip به‌دلیل نبود DSN هستند و parity suite روی PostgreSQL محلی 7/7 پاس شد.
- S3Geo: 23 گروه رفتاری روی Wheel v9 پاس؛ H3/raster/PDF/MCP، canary واقعی ParsPack S3 و آزمون رفتاری PostGIS روی container محلی پاس شدند. پذیرش میزبان واقعی هنوز فراهم نیست.
- E07/M6: **باز**. میزبان production/staging و attestation واقعی فراهم نیست؛ بازبینی مستقل reviewer در دسترس نبود. خودبازبینی به‌عنوان مستقل ثبت نشده.

## موانع بیرونی با اقدام لازم

- E05 / تأیید مستقل برچسب و شواهد: مالک پروژه باید Reviewer مستقل و واجد شرایط تعیین کند و بستهٔ `M6-independent-review-packet.fa.md` را به او بسپارد؛ Reviewer باید Freeze، برچسب‌های مرجع و شواهد policy/provider را بررسی و حکم امضاشده/قابل‌راستی‌آزمایی ثبت کند.
- E07 / پذیرش release target: مالک زیرساخت باید hostname و سطح Staging، دسترسی محدود، حدود منابع و مالک rollback را فراهم کند؛ سپس پذیرش نصب/health/provider/storage/kill switch/rollback روی Staging اجرا می‌شود. هیچ تغییر یا آزمونی روی Production در این مرحله انجام نشده است؛ برای ادعای Production acceptance مجوز و برنامهٔ جدا لازم است.
- S3Geo/PostGIS در مقصد: آزمون Wheel v9 روی PostGIS محلی پاس شد. اگر PostGIS در target فعال است، مالک زیرساخت باید DSN محدود Staging و دادهٔ آزمایشی فراهم کند؛ سپس همان fetch/filter/CRS/recovery suite در Staging اجرا می‌شود. اگر connector در target فعال نیست، این مورد به‌تنهایی معیار host gate نیست.
- اتصال PostGIS Staging و آزمون read-only در `M6-staging-access-check.json` ثبت شده است. رمز یا دادهٔ ویژگی‌ها ثبت نشده‌اند؛ SRID آزمایش روی 4326 تنظیم و تأیید شد.
