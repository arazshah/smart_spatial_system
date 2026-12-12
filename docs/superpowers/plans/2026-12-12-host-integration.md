# برنامه اجرای اتصال امن هسته به میزبان

> **برای مجری:** اجرای مرحله‌ای با `superpowers:executing-plans`؛ آزمون Red → Green برای هر اصلاح. بازبینی مستقل امنیت و کل تغییرات پیش از commit/انتشار الزامی است.

**هدف:** تحویل نسخه قابل پذیرش هسته و فرانت‌اند کامل برای adapter میزبان S3Geo.

**معماری:** cookie/CSRF و transport یکپارچه در React؛ dependencyهای auth/policy در FastAPI؛ یک context مورد اعتماد در هر worker با environment ثابت و filesystem مجزا. service مشترک، محیط مشترک یا runtime_dir تنها به‌عنوان راه‌حل چندکاربره معرفی نمی‌شوند.

**فناوری:** Python/FastAPI، React/Vite/Leaflet، pytest، Vitest/Testing Library و Playwright برای QA مرورگر، GitHub Actions و PyPI Trusted Publishing موجود.

**طرح:** [سند طراحی](../specs/2026-12-12-host-integration-design.md)

**وضعیت:** طراحی و برنامه در ۲۰۲۶-۱۲-۱۲ توسط کاربر تأیید شد؛ auto on. مراحل پیاده‌سازی، آزمون و بازبینی انجام شده‌اند؛ انتشار از مسیر PR/CI باقی است. نتیجه واقعی هر گروه و تفاوت دامنه آزمون با پیشنهاد اولیه در [گزارش اعتبارسنجی](../../HOST_INTEGRATION_VALIDATION.md) ثبت شده است. checkboxهای زیر checklist اولیه‌اند؛ گزارش اعتبارسنجی مرجع نتیجه اجراست.

## قیود سراسری

- فقط همین ریپو؛ بدون تغییر ریپوی خارجی S3Geo یا استقرار زنده.
- همه پنل‌ها، layout و امکانات فعلی باقی می‌مانند؛ متن UI و خطاهای داخلی انگلیسی. داده یا پرسش فارسی کاربر جزو متن ثابت UI نیست.
- OIDC، user DB، ACL اشتراک، quota تجاری، S3 پارس‌پک و عملیات میزبان خارج از دامنه.
- بدون کلید سرویس در build، JavaScript، localStorage یا URL مرورگر؛ بدون تغییر process-wide environment/cwd حین request.
- آزمون collection/install ناموفق جای Red ثبت نشود؛ نتیجه آزمون اجرا‌نشده یا وابستگی خارجی موجودنبوده صریح باشد.
- مسیرها/رفتار self-hosted بدون مهاجرت خودکار و مخرب حفظ شوند؛ breakingهای ضروری مستند شوند.
- نسخه پیشنهادی 0.8.0 و قرارداد 1.0.0؛ تخصیص نهایی پس از بررسی عدم اشغال نسخه.
- مستندات این مرحله مطابق محل موجود اسناد Superpowers در `docs/superpowers/` ذخیره شده‌اند؛ `.planning/` دستی تغییر نمی‌کند.

## تمرکز بازبینی

۱. لینک artifact یا redirect خارجی نباید header نشست/CSRF را به origin دیگر بفرستد؛ آزمون در task ۱ و ۲.

۲. رشته secret در YAML خراب، URL تو‌در‌تو یا upstream error نباید افشا شود؛ task ۴.

۳. process مجزا با cwd مستقل جلوی absolute path و egress را نمی‌گیرد؛ آزمون و محدودیت sandbox در task ۵.

۴. 401 هنگام درخواست دوم manifest/preview یا boot نباید draft/نتیجه قبلی را پاک کند؛ task ۳.

۵. build موفق از checkout اثبات نصب wheel یا تحویل UI نیست؛ دو محیط نصب جدا و archive اجراشده در task ۷ و ۸.

---

### مرحله ۱: قرارداد transport و auth مشترک

**فایل‌ها:** `frontend/src/api/client.js`، فایل جدید `frontend/src/api/transport.js`، `frontend/src/api/transport.test.js`، `frontend/src/api/client.test.js`، `frontend/package.json` و lockfile، `frontend/vite.config.js`، `frontend/.env.example`.

**رابط پیشنهادی:** `configureApi({baseUrl, getHeaders, onAuthError, policy, downloadSink})`؛ runtime اولیه از `window.__SMART_SPATIAL_HOST__` پیش از mount؛ `getHeaders({method,path}) -> HeadersInit | Promise<HeadersInit>`؛ `onAuthError({status,path,error})`؛ `ApiError` دارای `status`, `detail`, `path`؛ `request(path, options, responseType='json')` فقط داخلی. `API_BASE_URL` export سازگار از همان config مشتق شود؛ یک مسیر تنظیم واحد به‌جای baseهای متناقض.

- [ ] نصب محیط frontend تمیز؛ افزودن Vitest و تست مستقل transport. تست parameterized برای تمام wrapperهای فعلی، به‌ویژه دو تابع config، JSON، upload FormData، preview و header async نوشته شود.
- [ ] تست‌ها با base نسبی `/api/spatial` و trailing slash، base مطلق، `credentials: include`، CSRF برای mutation و عدم Content-Type دستی برای FormData اجرا شوند؛ شکست واقعی قبل از تغییر ثبت شود.
- [ ] transport مشترک پیاده شود؛ دو fetch config به آن منتقل شوند. خطای 401/403 با JSON، HTML/plain text، body خالی، callback خطادار، قطع شبکه و abort پوشش داده شود. client هیچ redirect/reload/retry خودکار نداشته باشد.
- [ ] `VITE_API_KEY` حذف شود؛ build guard وجودش را بدون چاپ مقدار رد کند؛ marker کلید در تست build منفی استفاده شود و در bundle/URL/storage یافت نشود. dev proxy بدون secret و migration نمونه localhost اضافه شود.
- [ ] همه تست‌ها اجرا و Red/Green با فرمان، test name و نتیجه ذخیره شود؛ lint/build اجرا شود.

### مرحله ۲: دانلود، document و preview یکپارچه

**فایل‌ها:** transport/client مرحله ۱؛ فایل‌های جدید `frontend/src/components/ArtifactLink.jsx` و تست آن؛ `OutputFilesPanel.jsx`، `WorkspaceTabs.jsx`، `InspectorPanel.jsx`؛ `tests/test_api_outputs.py` و آزمون فایل جدید hosted.

**رابط:** `downloadOutputFile(requestId,filename,options)` و `downloadDocument(requestId,filename,options)`؛ wrapper فایل upload موجود در API نیز ثبت/پوشش داده شود. `downloadSink({response, filename, signal})` hook میزبان برای stream؛ fallback Blob سقف صریح و قابل تنظیم دارد و در نبود Content-Length نیز شمارش streamed bytes را اعمال می‌کند. `outputFileUrl` صرفاً helper بدون secret باقی بماند و مسیر فعال UI از آن برای دورزدن transport استفاده نکند.

- [ ] آزمون failing باینری چندبخشی بزرگ، bytes/hash، محتوای خراب/ناشناخته، response بدون طول، 401/403، فایل حذف‌شده و لغو انتقال نوشته و اجرا شود.
- [ ] مؤلفه link با همان ظاهر و رفتار قابل مشاهده جای navigation خام را بگیرد؛ خطا inline و انگلیسی، بدون ازدست‌رفتن state. header به absolute URL بیرونی یا redirect بیرونی ارسال نشود؛ URL خارج از قرارداد authenticated API رد شود.
- [ ] preview سند HTML به‌صورت sandbox بدون script و بدون دسترسی به نشست یا فقط دانلود باشد؛ test اجرای اسکریپت و دسترسی parent اضافه شود. داده map/table همان panel موجود را استفاده کند.
- [ ] range/206 و traversal سمت API براساس رفتار واقعی FileResponse آزموده شوند؛ چیزی که پشتیبانی نمی‌شود در ماتریس ثبت شود. حد حافظه Blob و قابلیت مرورگر برای stream مستند شود.
- [ ] تست‌ها، lint/build و دانلود واقعی در مرورگر اجرا و شواهد ثبت شود.

### مرحله ۳: policy میزبان و حفظ workspace و پنل‌ها

**فایل‌ها:** `frontend/src/App.jsx`، `frontend/src/main.jsx`، تمام مؤلفه‌های دارای متن UI در `frontend/src/components/`، helper جدید policy، تست‌های frontend و سناریوهای جدید `frontend/e2e/host-integration.spec.js`؛ تنظیم Playwright.

**رابط:** `policy` شامل مجوز عملیات شناخته‌شده مانند `plugins.write`, `plugins.config.read`, `plugins.config.write`, `weights.read`, `weights.write`, `runtime.read`, `llm.smoke-test`, `data-sources.connect` است؛ default self-hosted مجاز، hosted configuration باید صریح باشد. UI مجوز enforcement نیست. میزبان می‌تواند همان policy را از پاسخ معتبر خودش تأمین کند؛ هسته user DB نمی‌سازد.

- [ ] تست failing برای query/session expired، 401 در درخواست ثانویه output، 403 preview و boot ناقص با پروژه/draft/result موجود نوشته و اجرا شود؛ work قبلی باید حفظ و خطا نمایش داده شود.
- [ ] پاک‌کردن زودهنگام state و catchهای پنهان‌کننده auth اصلاح شوند؛ رویداد میزبان منتشر شود، مدیریت ورود همچنان با میزبان.
- [ ] policy فقط اقدام غیرمجاز را محدود کند؛ پنل‌ها و توضیح دسترسی باقی بمانند. فهرست panelهای mountشده در `App`/`WorkbenchDrawer` و مؤلفه‌های موجود ولی mountنشده در baseline قفل و مقایسه شود.
- [ ] متن ثابت رابط، validation و fallbackها به انگلیسی ترجمه شود؛ locale نمایشی و جهت پایه بررسی شود؛ تشخیص زبان پرسش کاربر و متن نمونه لازم برای ورودی چندزبانه حذف نشود.
- [ ] E2E با mock gateway نشست cookie/CSRF: پروژه، upload، منبع خارجی، preview، query، map/table/report، history، feedback، plugins/config، weights/settings و خطاها در desktop/mobile اجرا شود. پنل غیرفعال/placeholder صریح ثبت شود.

### مرحله ۴: dependency میزبان و redaction سرور

**فایل‌ها:** `api/main.py`، `api/auth.py`، routerهای settings/weights در صورت نیاز؛ فایل جدید `api/host_integration.py` و `api/redaction.py`؛ `tests/test_api_host_integration.py` و `tests/test_api_config_redaction.py`؛ UI config مرحله ۳؛ فایل جدید schema عمومی `api/plugin_public_config.py` و آزمون schemaهای مجاز.

**رابط:** `create_app(..., auth_dependency=None, policy_dependency=None)`؛ ترتیب protected routerها: shared key موجود، سپس auth تزریقی، سپس policy؛ تزریق hook هیچ حفاظت موجودی را حذف نمی‌کند. اگر کلید سرور unset باشد dependency قدیمی no-op است، اما hook auth اجرا می‌شود. هر hook می‌تواند `HTTPException(401/403)` بدهد؛ میزبان identity معتبر را در `request.state` نگه می‌دارد. مسیر process-isolated به service resolver نیاز ندارد؛ در این انتشار اضافه نمی‌شود.

- [ ] تست failing برای همه routeهای محافظت‌شده از جمله config/upload/binary، انکار مستقیم mutation با 403 و نرسیدن به service و rejection هویت tenant مرورگر نوشته و اجرا شود. `/` و `/health` سازگار بمانند.
- [ ] hookهای کوچک بدون DB/OIDC اضافه شوند؛ dependency async و sync و error propagation آزموده شود. auth سفارشی نباید startup warning نادرست «کاملاً بدون auth» بدهد.
- [ ] fixtureهای nested credential، YAML خام و مثال، comment، URL دارای userinfo/query، YAML خراب و پیام upstream نوشته شوند؛ redaction پاسخ و خطا قبل از پیاده‌سازی شکست بخورد.
- [ ] schema/allowlist صریح فیلدهای عمومی اضافه شود؛ config بدون schema فقط metadata می‌دهد و read/write محتوای آن رد می‌شود. parsed و YAML و مثال نمایشی تنها از allowlist تولید شوند و raw/comment/example فایل هرگز ارسال نشوند. secret زیر کلید نامتعارف نیز در تست پوشش داده شود. write عمومی به‌صورت merge مسیرهای مجاز secret سمت سرور را حفظ کند و فیلد خارج allowlist رد شود. URL runtime بدون userinfo/query حساس و parser/upstream error با پیام عمومی باشد. آزمون خواندن → ویرایش مجاز/غیرمجاز → حفظ secret روی دیسک الزامی است.
- [ ] policy برای عملیات global فهرست شود؛ query/connector اجازه اجرای قابلیت خطرناک را از پنهان‌بودن UI نتیجه نگیرد. allowlist ماژول‌ها و محدودیت مسیرهای legacy مستند/آزموده شود.
- [ ] آزمون‌های self-hosted auth موجود و آزمون‌های جدید اجرا شوند؛ security-engineer مستقل این تغییرات را بازبینی کند و موارد blocking برطرف شوند.

### مرحله ۵: جداسازی وضعیت و restart

**فایل‌ها:** `orchestrator/service.py` فقط wiring/config؛ `orchestrator/plugin_state.py`؛ `smart_spatial_system/application/services/request_history_service.py` و `feedback_proposal_service.py`؛ storage مستقل جدید `smart_spatial_system/infrastructure/history_store.py`؛ `tests/test_host_process_isolation.py`، `tests/test_history_persistence.py` و helper subprocess؛ نمونه جدید `examples/host_integration/`.

**رابط:** افزودن `plugin_state_path` و `history_path` اختیاری به `OrchestratorServiceConfig`؛ weights_path موجود استفاده شود. `history_path=None` رفتار حافظه‌ای قبلی؛ JSON versioned و atomic برای recordهای JSON-safe، feedback به‌روزرسانی‌شده و محدودیت retention. hook persist بعد از feedback پیش از پاسخ موفق. proposal collector حافظه‌ای تا زمانی که reconstruction دقیق آزموده نشده، موقتی اعلام شود.

- [ ] پیش از تغییر دو subprocess با config/cwd/env مستقل اجرا شوند؛ شناسه‌های یکسان و داده متفاوت برای تمام ردیف‌های موجودی وضعیت نوشته و خوانده شوند. آزمون restart history/feedback و مسیر plugin state صریح باید روی کد پیشین fail شود.
- [ ] wiring کمینه و persistence اختیاری اضافه شود؛ نوشتن اتمیک و lock برای رقابت threadهای یک worker؛ فایل خراب/نسخه ناشناخته و record غیرقابل serialization با خطای روشن. restore متکی به pickle نباشد.
- [ ] helper نمونه startup با environment ثابت در subprocess بسازد؛ packaged config به writable directory مستقل seed شود؛ cwd/config، weights، uploads/projects/outputs/reports/cache در manifest مشخص باشند. هیچ `os.environ` یا `os.chdir` در مسیر request تغییر نکند.
- [ ] دو فرایند هم‌زمان و restart دوباره تست شوند؛ config و state و weights و bytes فایل و history/feedback هر context مستقل بماند. ماندگاری سایر storeهای موجود هم با restart تأیید شود.
- [ ] مسیرهای plugin دارای output_path دلخواه و credential/connection environment با OS sandbox محدود شوند؛ اگر runner امکان اثبات container sandbox ندارد، آزمون subprocess فقط جداسازی state را اثبات کند و محدودیت امنیتی صریح بماند. فرایند مستقل به‌تنهایی tenant-safe معرفی نشود.

### مرحله ۶: ماتریس کامل و راهنمای مهاجرت

**فایل‌ها:** مستندات جدید `docs/HOST_INTEGRATION.md`، `docs/HOST_API_MATRIX.md`، `docs/MIGRATION_0_7_TO_0_8.md`؛ snapshot نسخه‌دار schema و manifest `docs/contracts/host-v1/`؛ `frontend/README.md`، `docs/DEPLOYMENT.md`، `CLAUDE.md`؛ تست جدید `tests/test_host_contract_inventory.py`.

- [ ] inventory exportهای client، تمام routeهای router/OpenAPI و تمام panelها استخراج شود؛ آزمون پوشش matrix در برابر inventory نوشته شود و برای ردیف‌های غایب fail شود.
- [ ] ماتریس method/path، payload/validation واقعی، نوع output، اجرای هم‌زمان HTTP در مقابل job async، progress/cancel واقعی، فایل، optional dependency، policy و ارتباط panel/client تکمیل شود. endpointهای بدون wrapper و placeholderها صریح باشند.
- [ ] نمونه فاقد secret برای gateway cookie/CSRF، ارتباط server-to-server کلید و worker مستقل ارائه شود؛ proxy local راه مهاجرت self-hosted از VITE_API_KEY باشد. نمونه config فقط placeholder غیرحساس داشته باشد.
- [ ] runtime_dir در برابر تمام stateها، persistence/retention، sandbox، backupهای config و عدم پشتیبانی shared service توضیح داده شود؛ مرز مسئولیت quota/ACL/login/MCP میزبان روشن باشد.
- [ ] inventory test و بررسی manual schemaهای dict آزاد در برابر router/service انجام شود؛ متن درخواست/پاسخ نمونه با عملکرد واقعی تطبیق داده شود.

### مرحله ۷: بازتولید، شواهد واقعی و بازبینی

**فایل‌ها:** CI، گزارش جدید `docs/HOST_INTEGRATION_VALIDATION.md`، ابزار smoke جدید `scripts/verify_host_release.py`، تنظیم آزمون frontend، در صورت ضرورت lockfile وابستگی‌ها.

- [ ] محیط Python تمیز بساز، وابستگی‌های موجود را نصب کن و baseline واقعی backend ثبت کن؛ full pytest و ruff پس از اصلاحات اجرا شوند. آزمون missing optional extras جدا از محیط full extras باشد؛ PostGIS/LLM واقعی تنها در صورت داشتن سرویس آزموده اعلام شود.
- [ ] `python -m build`؛ wheel در venv جدید خارج checkout نصب شود؛ import، CLI serve، health، plugin config fallback، persistence و smoke upload/query بدون تکیه بر source path اجرا شود.
- [ ] از source/archive تمیز `npm ci`، frontend tests، lint، build و مرورگر اجرا شود؛ supported Node دقیق pin شود. advisoryهای npm نصب فعلی تحلیل و موارد مؤثر بر artifact/مسیر build رفع یا با دلیل صریح blocker اعلام شوند؛ blind upgrade انجام نشود.
- [ ] security-engineer پیش از commit و reviewer مستقل برای کل diff؛ blockingها رفع و فقط آزمون‌های متأثر تکرار شوند. CI باید frontend tests و wheel-install smoke را شامل شود، نه فقط build.
- [ ] گزارش واقعی شامل محیط/فرمان/تعداد pass/fail/skip و Red/Green هر گروه و محدودیت آزمون‌ها تهیه شود؛ هیچ نتیجه‌ای از این برنامه پیشاپیش successful ثبت نشود.

### مرحله ۸: نسخه و انتشار قابل راستی‌آزمایی

**فایل‌ها:** `pyproject.toml`، `CHANGELOG.md`، نسخه frontend؛ `scripts/package_frontend.py` جدید؛ `.github/workflows/publish.yml` و `tag-release.yml`؛ تست بسته‌بندی جدید و release manifest.

- [ ] پس از بررسی tagها/PyPI، شماره آزاد نهایی انتخاب شود؛ version از یک منبع مشترک خوانده شود. تست mismatch version/tag/commit و نبود archive/checksum در تحویل نوشته و fail شود.
- [ ] archive فرانت‌اند کامل `smart-spatial-system-<version>-frontend.tar.gz` با dist و manifest شامل commit دقیق، نسخه PyPI هدف و contract version ساخته شود؛ SHA256SUMS جدا باشد. secret scan و بازکردن/اجرای archive آزموده شود.
- [ ] workflow انتشار build/test gating داشته باشد؛ frontend archive با wheel/sdist مخلوط و به PyPI ارسال نشود. archive و checksum و manifest روی GitHub Release همان tag منتشر شوند؛ artifact موقت Actions به‌تنهایی نشانی پایدار تحویل نیست.
- [ ] PR مطابق workflow واقعی پروژه و review آماده شود، checks موفق روی commit نهایی بررسی شوند؛ سپس فقط طبق مجوزها/حفاظت branch و محیط، merge و Tag Release/Publish انجام شود. force-push یا دورزدن حفاظت انجام نشود.
- [ ] انتشار PyPI و GitHub assets با دانلود مستقل تأیید و checksum تطبیق داده شود؛ wheel منتشرشده نیز در محیط تمیز آزموده شود. اگر دسترسی/approval محیط موجود نبود candidate قابل بررسی و مانع دقیق تحویل شود.
- [ ] تحویل نهایی دقیقاً شامل نسخه PyPI واقعاً منتشرشده یا «منتشر نشده»، tag و commit، محل و SHA-256 فرانت‌اند، نسخه قرارداد، breakingها، قابلیت‌های آزموده‌شده و محدودیت‌ها باشد. S3Geo فقط پس از پذیرش خودش pin می‌کند.

## دروازه تصمیم

تأیید این طرح/برنامه برای شروع پیاده‌سازی لازم است؛ انتخاب فنی پیشنهادی process-isolated است. تأیید طرح به معنی اثبات جداسازی یا موفقیت انتشار نیست. اجرای خودکار دروازه‌ها تنها با دستور صریح `auto on` فعال می‌شود؛ مجوز انتشار درخواست اصلی حفظ شده و در پایان دوباره بی‌دلیل پرسیده نخواهد شد.
