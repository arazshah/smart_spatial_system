# دفتر پیشرفت M6 — اجرای نهایی E05 تا E07

> **الحاقیهٔ وضعیت نهایی محلی — ۲۰۲۶-۱۲-۲۲، جایگزین وضعیت اجرایی قدیمی پایین این فایل است.** بخش پایین تاریخچهٔ snapshot قبلی را نگه می‌دارد و نباید مبنای وضعیت فعلی قرار گیرد.

## وضعیت جاری و شواهد نهایی این اجرا

**وضعیت کلی: منتظر اقدام بیرونی — تکمیل نشده است.** دو مسیر E05 و E07 مستقل‌اند و با آماده‌شدن هرکدام، فقط همان مسیر ادامه می‌یابد؛ لازم نیست مسیر دیگر آماده باشد.

### الحاقیهٔ تحویل محلی نسخهٔ 0.10.0 — ۲۰۲۶-۱۲-۲۲

**تحویل محلی انجام شد؛ معیار اصلی M6 بسته نشده است.** نسخهٔ 0.10.0 فقط به‌صورت Wheel و Docker image محلی ساخته و روی همین سیستم آزموده شد. هیچ سروری تغییر نکرد و چیزی به PyPI یا میزبان Staging/Production منتشر نشد.

- از image نهایی `sha256:82f3a31b7c2bd4273a369a5c9495a006c73c088cf4c21f3c2c260f8d0c583d4f`، suite کامل در container محدودشده اجرا شد: **3078 passed، 4 skipped، 0 failed، 34 warnings** در 141.79 ثانیه؛ شبکهٔ container قطع بود.
- Compose محلی: health=200/ok، OpenAPI=200 با 40 route، connectors=200 با 14 connector؛ مسیر واقعی `POST /query` برای NDVI از raster دو‌باندی تا خروجی آستانه‌ای polygon با HTTP 200 و `success=true` پاس شد. در این درخواست هیچ LLM یا Jev فراخوانی نشد.
- کانتینر با توقف graceful خارج شد، OOM نداشت، restart count صفر بود و volume محلی نگه داشته شد. حد منابع: 2 CPU، 4 GiB RAM و 256 PID.
- Wheel تازه در محیط مستقل و خارج checkout نصب شد؛ `pip check` پاس، **23 گروه آزمون رفتاری S3Geo پاس**؛ فایل `.env` در Wheel نبود و هیچ تطبیق رشتهٔ دقیق با 5 متغیر secret غیرخالی پیدا نشد. SHA-256 بسته در `M6-local-release-0.10.0.json` ثبت شده است.
- از مسیر Wheel نصب‌شده و API عمومی S3Geo، PostGIS فقط‌خواندنی یک feature با خروجی `EPSG:4326` برگرداند؛ هیچ نوشتن یا تغییر schema انجام نشد.
- `.env` در Git track نیست؛ scan رشته‌های secret بیرون از `.env` نتیجهٔ صفر داد؛ image نیز `.env`، build، dist و داده‌های محلی را در بر ندارد. `.env.example` مستقیماً به‌عنوان env-file برای اجرای container استفاده شد و health=ok داد؛ کلیدهای ارائه‌دهنده اختیاری و خالی‌اند.
- چهار skip صریحاً باز می‌مانند: دو تست QGIS چون `qgis.core` داخل image نیست؛ دو تست PostgreSQL چون suite ایزوله `POSTGRES_TEST_DSN` ندارد. تست‌های معادل QGIS/PostgreSQL که در شواهد قبلی اجرا شده‌اند جایگزین این شمارش نیستند.
- **E05 باز است** و منتظر Reviewer مستقل برای بررسی Freeze، برچسب‌های مرجع و شواهد است. **E07 باز است** و پذیرش برنامه روی Staging اجرا نشده. **M6 از نظر Gate اصلی باز است.** `Auto-act` خاموش است؛ Holdout و Jev در این تحویل تکرار نشدند.

شاهد اجرایی کامل: `M6-local-release-0.10.0.json`. این «تحویل محلی انجام شد» مستقل از وضعیت Gate است و پذیرش Staging/Production محسوب نمی‌شود.

### الحاقیهٔ همین اجرا

- Jev زنده در Policy Engine با ورودی خارج از Holdout v6 واقعاً فراخوانی شد؛ `JevHTTPTransport` پاسخ مدل `jev-1.14.0` را داد. انتظار و نتیجهٔ نهایی هر دو `waiting_for_input`، `patch_count=0` بودند؛ تصمیم خام `ABSTAIN` با احتمال ۰٫۵۶ ثبت شد و هیچ patch اجرا نشد. Auto-act خاموش است.
- جزئیات hash/usage/budget و تصمیم در `M6-live-jev-policy-e2e.json`.
- رزرو پیش از تماس `$0.000066836`، هزینهٔ ورودی ثبت‌شده `$0.000031713`؛ ماندهٔ محافظه‌کارانه پس از درخواست `$0.949280249` از سقف تجمعی یک دلار. هیچ معیار یا threshold Holdout تغییر نکرد و Holdout تکرار نشد.
- PostGIS واقعی در محیط **محلی و ایزوله** با Wheel v9 تست رفتاری شد: `s3geo.orchestrator.CapabilityRegistry → fetch_postgis_layer` یک رکورد درست با CRS=`EPSG:4326` و فیلتر SQL مورد انتظار برگرداند. container پس از آزمون متوقف شد. این شاهد جای پذیرش میزبان را نمی‌گیرد.
- **E05 — منتظر مالک پروژه:** Reviewer مستقل هنوز تعیین نشده؛ بستهٔ بازبینی موجود و آماده است، اما ارزیابی مستقل و attestation برچسب‌ها انجام نشده.
- **E07 — منتظر اقدام تکمیلی مالک پروژه/زیرساخت:** PostGIS Staging آماده و smoke read-only پاس است؛ مالک rollback به‌صورت `project_owner` ثبت شد. آدرس سرویس Staging، توکن‌های محدود، release IDها، حدود منابع و روش rollback هنوز خالی‌اند.
- PostGIS در Staging: پس از اصلاح credential و SRID، مسیر Wheel v9 و S3Geo registry روی `public.osm_places` با شرط `geom IS NOT NULL` یک feature با CRS=`EPSG:4326` برگرداند. آزمون read-only بود و هیچ داده/schema تغییر نکرد. شاهد: `M6-staging-access-check.json`.
- PostGIS config: مالک `POSTGIS_TEST_EXPECTED_SRID=4326` را اصلاح کرد؛ مقدار در catalog دیتابیس معتبر است و smoke با همان مقدار از مسیر Wheel/S3Geo پاس شد. ورودی‌های smoke (`public.osm_places`, `geom`, `geom IS NOT NULL`) نیز در `.env` ثبت شدند.
- **Staging برنامه:** `M6_STAGING_BASE_URL` و دسترسی/اطلاعات release هنوز در `.env` نیست؛ آزمون host پذیرش اجرا نشده است. مسئول rollback به‌صورت `project_owner` ثبت شده و فیلدهای خالی Staging در `.env` و `.env.example` آماده‌اند.

| بخش | وضعیت جاری | شاهد / محدودیت باقیمانده |
|---|---|---|
| معیار انگلیسی Holdout v6 | **پاس طبق Freeze** | حداقل ۱۲۰ نمونه برقرار؛ ۰ False Acceptance از ۸۰ غیر-PROCEED؛ precision=1.00، recall=0.95، coverage=0.9917 و abstention=0.0083. Freeze برای Recall حد عددی ندارد؛ Holdout دوباره اجرا نشده و threshold همان 0.45 مانده است. |
| فارسی Holdout v6 | **پاس طبق Freeze** | 120 نمونه، 0 False Acceptance؛ precision/recall/coverage=1.00 و abstention=0؛ threshold همان 0.55. |
| E05 Gate | **منتظر اقدام بیرونی / باز** | Holdout طبق Freeze پاس؛ Policy Engine با Jev زنده و ورودی مستقل نیز در انتظار نهایی `waiting_for_input`/بدون patch پاس شد. مالک پروژه باید Reviewer مستقل تعیین و بسته را تحویل دهد تا Freeze، برچسب‌های مرجع و شواهد تصمیم بررسی شوند. Auto-act خاموش است. |
| Decision/Policy E2E | **Tested + Passed؛ Jev زنده** | Jev واقعی `ABSTAIN` داد؛ deterministic runtime انتظار را به `waiting_for_input` با `patch_count=0` رساند. پاسخ مدل `jev-1.14.0`، transport واقعی و ledger هزینه ثبت شدند. |
| QGIS MCP bridge | **رفع شد / Tested** | root cause: subprocess از checkout به‌جای محیط نصب MCP اجرا می‌شد و `anyio` را پیدا نمی‌کرد. پس از fix انتخاب site و cwd، فایل QGIS E2E: **5 passed**؛ شامل دو تست قبلاً خطادار. |
| Docker full suite | **Tested / Passed محلی** | image تازه، **3078 passed / 4 skipped / 34 warnings** در 283.93s؛ `/health` برابر `status=ok`. دو skip QGIS: `qgis.core` داخل image نیست؛ host QGIS suite برابر 5 passed. دو skip PostgreSQL: DSN به‌صورت پیش‌فرض نیست؛ با DB محلی 7/7 parity tests پاس شدند. |
| S3Geo Wheel v9 | **23 گروه رفتاری Passed** | نصب مستقل خارج checkout، hash `80dc194fee8f5fe650d792f5ebdcde5840089880049f38503d9aca5f2352bd64`; includes query scripted, real DAG, plugins, validators, persistence, scoped cache, budget, replay, worker/scheduler, handoff and authorized AnalysisApplication E2E. |
| Optional extras | **Positive + missing behavior Tested** | H3، rasterio، WeasyPrint، psycopg و MCP extra در `/tmp/s3geo-m6-extras-venv9`؛ H3 output=1، GeoTIFF 2×2، PDF=9694 bytes، MCP=82 tools؛ PostGIS connection فقط به port بستهٔ localhost رفت، DB واقعی ندارد. سرویس S3 واقعی آزموده نشده. |
| S3Geo completeness | **بخشی Passed؛ Gate باز** | AnalysisApplication و 23 گروه پاس؛ canary واقعی ParsPack S3 با put/get/hash/delete پاس و پاک‌سازی شد؛ آزمون رفتاری PostGIS روی container محلی با Wheel v9 نیز پاس. query عمومی با Jev زنده در این اجرا پوشش داده نشد. |
| E07 / independent review | **منتظر اقدام بیرونی / باز** | بسته آماده است ولی reviewer مستقل/امضای قابل‌راستی‌آزمایی در دسترس نیست؛ خودبازبینی مستقل شمرده نشده است. این مسیر جدا از آماده‌سازی Staging است. |
| Host acceptance / M6 | **منتظر اقدام بیرونی / باز** | PostGIS read-only smoke با SRID=4326 پاس شد و rollback owner به‌صورت project_owner ثبت است. آدرس/token/release/resource/rollback method سرویس Staging هنوز خالی‌اند؛ پس از تکمیل آن‌ها پذیرش کامل اجرا می‌شود. |
| Docker app روی سیستم کاربر | **Tested + Passed محلی** | Health=200/ok، OpenAPI=200، connectors=200؛ دو CPU، ۴ GiB RAM، PID=256؛ stop graceful و restart تا healthy پاس شد؛ volume حفظ و container در پایان خاموش شد. این شاهد جای Staging را نمی‌گیرد؛ JSON در `M6-local-docker-acceptance.json`. |

- سقف تجمعی E05: upper bound ثبت‌شده **$0.050688038 از $1.00**؛ ماندهٔ محافظه‌کارانه **$0.949311962**. این نوبت هیچ تماس provider جدیدی نزد و Holdout v6 را تکرار نکرد.
- شواهد تفصیلی: `M6-v6-final-evidence.fa.md`; snapshot ورود Reviewer: `M6-independent-review-packet.fa.md`; آزمون Wheel: `scripts/verify_s3geo_wheel.py`; JSON Wheel/extras/S3: `M6-s3geo-wheel-v9-behavior.json`; ماتریس API: `docs/S3GEO_PUBLIC_API.md`.

**حکم جاری:** معیار English Holdout طبق Freeze صریحاً **پاس** است، اما E05 به‌خاطر استقلال برچسب‌ها و نبود runtime Jev E2E باز است. Docker و کارهای رفتاری S3Geo محلی انجام شده‌اند؛ Reviewer مستقل و پذیرش واقعی زیرساخت بیرونی باقی است. E07 و M6 بازند و Auto-act خاموش است.

**وضعیت: In Progress؛ Gate باز است.** M0 تا M5 طبق دفترهای تأییدشده بسته‌اند. گزارش حاضر وضعیت و شواهد اجرای ۲۰۲۶-۱۲-۲۱ را ثبت می‌کند. هیچ معیار پذیرش حذف یا سبک‌تر نشده است.

## وضعیت الزام‌ها

| بخش | وضعیت | شواهد و مانده |
|---|---|---|
| معماری Decision Engine | **Implemented + Tested** | تصمیم‌های قابل‌محاسبه در policy قطعی backend می‌مانند. مدل از `needs_decision` اجازهٔ `CONTINUE/PARTIAL/PROCEED/RUN` ندارد؛ `unsupported_operation` هم بدون رأی مدل `STOP` می‌شود. اجرای regression متمرکز سبز است. |
| E05 — ارزیابی Jev | **Tested؛ پذیرش runtime باز** | tuning فارسی ۴۴ و انگلیسی ۳۶؛ thresholdهای freeze‌شده ۰٫۵۰ و ۰٫۶۵. Holdout v4 معتبر ۱۲۰ پاسخ هر زبان: FA=۰، FAR=۰/۹۰، Wilson 95%=[۰، ۰٫۰۴۰۹۴]. recall فارسی ۰٫۶۰۰ و انگلیسی ۰٫۷۶۷؛ FRR به‌ترتیب ۰٫۴۰۰ و ۰٫۲۳۳. v3 superseded شد چون ده نمونهٔ فارسی distance فاقد target بودند؛ v4 با پیش‌شرط کامل است. Jev raw در فارسی ۹ distance صحیح را اشتباهاً ASK_USER کرد؛ threshold انگلیسی ۷ PROCEED صحیح را abstain کرد. outcome نهایی post-policy اندازه‌گیری نشده و profile مورداعتمادی صادر نشده؛ Auto-act خاموش است. |
| E05 — دیتاست قبلی | **Failed / Superseded** | Holdout v1 برای نمونه‌های PROCEED ورودی GIS خالی داشت؛ recall=۰. به‌عنوان نقص کیفیت دیتاست ثبت شد و در انتخاب threshold استفاده نشد. v2 با لایه/CRS/فیلد/شبکه/رستر صریح، خانواده‌های تازه و hash مستقل ساخته شد. |
| E05 — v3 holdout | **Failed / Superseded** | ۱۰ مورد فارسی distance برای PROCEED، target layer نداشتند؛ مدل ASK_USER درست گفت. این موارد از شواهد پذیرش خارج شدند و از v4 با target کامل جدا شد. |
| E05 — بودجه | **Tested** | hard reservation پیش از تماس و نگه‌داری هزینهٔ درخواست‌های نامطمئن فعال است. upper-bound تجمعی محافظه‌کارانه، شامل کمپین‌های قبلی و ledgerهای runtime reset‌شده، **$0.024752911 از سقف $1.00** است. مقدار تجمعی در runner hard-coded شده تا پاک‌شدن `/tmp` بودجه را از نو آغاز نکند؛ جزئیات حساب در JSON v4 ثبت است. |
| E06 — Docker و health | **Implemented + Tested** | image ساخته و کانتینر با health `healthy` بالا آمد. حدود واقعی container: ۲٬۰۰۰٬۰۰۰٬۰۰۰ NanoCPU و ۴٬۲۹۴٬۹۶۷٬۲۹۶ بایت RAM. |
| E06 — workload GIS | **Tested / Passed محلی** | ۲۰ context همزمان، ۶۰٬۰۰۰ منبع nearest، ۶۰٬۰۰۰ منبع join، ۴۰۰ مقصد/zone، ۲٬۹۴۹٬۱۲۰ سلول رستر؛ ۰ خطای plugin. زمان کل ۱۰۲٫۸۴s، P50/P95/P99 context حدود ۸۸٫۰/۱۰۲٫۲/۱۰۲٫۸s، throughput=۰٫۱۹۴ context/s، CPU process=۱۰۹٫۷s، اوج RSS=۲۷۲٬۱۵۶ KiB. |
| E06 — API تا plugin | **Tested / Passed محلی** | ۲۰/۲۰ context تکمیل و جداسازی context ۲۰/۲۰ برقرار؛ P50/P95/P99≈۳۰٫۱۳/۳۰٫۵۳/۳۰٫۵۴s، throughput≈۰٫۶۵۱ context/s، ۰ خطا. اجرای اول به timeout داخلی ۱۰s خورد؛ مهلت workload به ۶۰s افزایش یافت و نتیجهٔ دوم پاس شد. |
| E06 — Fault campaign و کل suite در Docker | **Tested / Passed محلی** | پس از آخرین تغییر Jev، image بازسازی و suite کامل در container محدودشده اجرا شد: **۳۰۵۹ passed، ۴ skipped، ۰ failed** در ۱۷۱٫۹۳s. `/health` واقعی `status=ok` داد و health container برابر `healthy` بود؛ محدودیت تأییدشده ۲ CPU و ۴ GiB RAM. |
| S3Geo | **Implemented + Tested** | ریشه ۲۵۶ export، adaptive ۱۴۳ export؛ import/star/lazy و اجرای ranking validator و SQLite store آزموده شده‌اند. ماتریس و راهنمای API در `docs/S3GEO_PUBLIC_API.md` است. wheel تازهٔ پس از adapter fix با SHA-256 `77b3ebef9accc0ecea85180760500163855f7f55da2a3f5ace0be85d122fcd06`; در venv کاملاً مستقل، بدون system-site-packages و خارج checkout نصب شد، `pip check` سبز و validator/store/identity matcher عملکردی پاس شدند: `clean-wheel-ok 256 passed`. |
| E07 — بازبینی مستقل | **Blocked** | بازبین مستقل در این اجرا در دسترس نبود؛ خودبازبینی به‌عنوان مستقل ثبت نشده است. |
| E07 — میزبان/attestation/rollback | **Blocked** | staging و production هنوز تعیین نشده؛ امضای مورداعتماد، host-specific S3/ParsPack، feature flag/kill switch و rollback واقعی نیازمند زیرساخت و تأیید بیرونی‌اند. راهنما و ماتریس محلی تکمیل‌اند. |

## قراردادهای آمار E05

- False Acceptance: انتخاب نهایی thresholded مدل برابر `PROCEED` باشد، در حالی‌که برچسب مستقل `PROCEED` نیست.
- False Rejection: برچسب مستقل `PROCEED` باشد ولی پیش‌بینی thresholded `PROCEED` نباشد.
- `wrong_non_abstain` خطای چندکلاسهٔ غیر-abstain را جدا می‌شمارد؛ `ASK_USER` در برابر `UNSUPPORTED` با False Acceptance یکی نیست.
- Confusion matrix برای خروجی raw مدل و خروجی thresholded جدا است؛ مخرج‌های precision/recall/FAR/FRR/coverage/abstention در JSON درج شده‌اند.
- Wilson 95% برای نرخ‌های دوجمله‌ای و bootstrap بازتولیدپذیر 95% برای Brier/ECE درج شده است. holdout در tuning استفاده نشده؛ `M6-E05-frozen-config-v2.json` و hashهای tuning/holdout/prompt معیارها را ثبت می‌کنند.
- نمونه‌ها سناریوهای تدوین‌شدهٔ GIS هستند، نه log واقعی کاربران. برچسب‌ها هنوز attestation مستقل ندارند؛ این محدودیت مانع auto-act است.

## شواهد اجرایی

- `M6-fresh-v2-tuning.json`, `M6-fresh-v2-holdout.json`, `M6-E05-frozen-config-v2.json`
- `M6-fresh-v3-holdout.json`, fixture `tests/fixtures/backend_intelligence/m6-fresh-holdout-v3.json`, `M6-E05-frozen-config-v3.json`
- `M6-fresh-v4-holdout.json`, fixture `tests/fixtures/backend_intelligence/m6-fresh-holdout-v4.json`, `M6-E05-frozen-config-v4.json`
- `M6-runtime-container-v2.json` — نتایج workload container محدودشده
- `decision-policy-contract.fa.md` — ماتریس عملیات، پیش‌شرط‌ها و مرز مدل/backend
- `M6-jev-evaluation.fa.md` — تحلیل خطاهای کمپین‌های قبلی و نتیجهٔ E05
- `host-acceptance-matrix.fa.md`, `server-prerequisites-deployment.fa.md` — موارد بیرونی و راه پذیرش

## Gate M6 / E07

- [ ] E05: benchmark v4 اجرا شده و FAR CI ثبت است؛ recall فارسی پایین، برچسب‌ها فاقد attestation مستقل و final runtime policy outcome اندازه‌گیری نشده است؛ trusted profile صادر نشده.
- [x] E06: workload ۲۰-context، API health و کل suite/fault tests بعد از آخرین تغییر، داخل Docker محدودشده پاس شدند: ۳۰۵۹ passed، ۴ skipped، ۰ failed.
- [x] S3Geo: API matrix، functional checks و نصب/اجرای wheel در محیط مستقل پاس شدند.
- [ ] بازبینی مستقل correctness/security.
- [ ] میزبان واقعی، attestation معتبر، feature flag/kill switch و rollback واقعی.

**حکم:** بخش‌های قابل‌آزمون محلی E06 و S3Geo پاس شده‌اند. E05 هنوز معیار پذیرش نهایی را پاس نکرده؛ بازبینی مستقل و پذیرش میزبان واقعی نیز Blocked هستند. بنابراین E07 و M6 بسته نیستند و Gate باز است.
