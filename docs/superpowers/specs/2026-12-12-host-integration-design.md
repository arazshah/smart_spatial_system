# طرح اتصال هسته Smart Spatial System به میزبان S3Geo

تاریخ: ۲۰۲۶-۱۲-۱۲ — وضعیت: تأییدشده توسط کاربر؛ پیاده‌سازی و بازبینی انجام شده، انتشار تابع CI و workflow رسمی است.

## هدف و دامنه

آماده‌سازی نسخه بعد از 0.7.0 برای استفاده از **همه فرانت‌اند موجود همین ریپو** پشت gateway نشست‌محور S3Geo؛ همراه با قرارداد نسخه‌دار، جداسازی قابل‌آزمون وضعیت و تحویل مستقل فرانت‌اند. تمام تغییرات فقط در ریپوی `smart_spatial_system` انجام می‌شود. هیچ عملیاتی روی ریپوی خارجی S3Geo یا `live.s3geo.com` مجاز نیست.

OIDC، حساب کاربر، فضای شخصی، ACL اشتراک خصوصی، سهمیه مدل، سوپرادمین، S3 پارس‌پک و استقرار میزبان خارج از هسته هستند. هسته درباره اعتبار `tenant_id` یا `user_context` مرورگر ادعایی نمی‌کند. قرارداد frontend/API از قرارداد MCP متمایز است؛ حفظ آزمون‌های MCP الزامی است، ولی میزبان مسئول احراز هویت و سهمیه MCP است.

## شواهد بازبینی

مبنای محلی: `main`، tag برابر `v0.7.0`، commit برابر `302759b052032b92ba1db69ed7941cf132a69b1c`؛ working tree پیش از بازبینی پاک بود. یافته‌های زیر از خواندن کد هستند و اثبات runtime محسوب نمی‌شوند.

| موضوع | واقعیت فعلی | شکاف قابل اقدام |
|---|---|---|
| transport | `frontend/src/api/client.js`: fetch مشترک با base مطلق localhost و کلید build-time | مسیر نسبی، تنظیم runtime، cookie credentials، hook header/CSRF و خطای نوع‌دار ندارد |
| config | دو تابع config مستقیم fetch می‌کنند | قرارداد auth مشترک دور زده می‌شود |
| فایل‌ها | `OutputFilesPanel` و `WorkspaceTabs` لینک خام؛ `InspectorPanel` لینک document/result می‌سازد | hook header و واکنش خطای مشترک روی navigation اعمال نمی‌شود |
| خطا | `App.handleRunQuery` نتیجه/لایه/manifest قبلی را پیش از درخواست پاک می‌کند | 401/403 باید draft، پروژه، داده و نتیجه قبلی را حفظ کند |
| auth | `api/auth.py`: کلید مشترک اختیاری، مخصوص تیم self-hosted | احراز هویت چندکاربره نیست؛ نبود کلید فقط warning ایجاد می‌کند |
| service | `api/support.py`: همواره `app.state.service` | policy/auth dependency قابل تزریق رسمی وجود ندارد |
| افزونه | GET config هم `raw_yaml` و هم `parsed` و مثال YAML می‌دهد | حذف credential از تمام نمایش‌ها و خطاها لازم است |
| runtime | مقدار کلید LLM مستقیم برنمی‌گردد؛ base URL خام environment نمایش داده می‌شود | URL دارای userinfo/query secret و پیام خطای upstream باید بررسی و پوشانده شود |
| UI | پنل‌ها کامل‌اند اما بسیاری متن‌های رابط فارسی‌اند | ترجمه متن رابط و خطای داخلی به انگلیسی با حفظ پنل‌ها و امکانات |
| progress | routerهای HTTP endpoint progress/cancel ندارند | مؤلفه نمایشی نباید progress واقعی یا cancel سمت سرور معرفی شود |
| انتشار | `publish.yml` فقط wheel/sdist می‌سازد و با Trusted Publishing می‌فرستد | artifact مستقل فرانت‌اند، checksum، manifest ارتباط نسخه و commit و gate آزمون انتشار وجود ندارد |

### فهرست وضعیت قابل‌تغییر

| وضعیت | مالک/مسیر فعلی | ماندگاری فعلی و مرز جداسازی |
|---|---|---|
| uploads | `UploadStorage`؛ `RuntimePaths.uploads` یا override | فایل و metadata دیسکی؛ mount مستقل |
| projects | `ProjectStore`؛ `RuntimePaths.projects` یا override | JSON دیسکی؛ mount مستقل |
| outputs | `OutputStorage`؛ `RuntimePaths.outputs` یا override | manifest و فایل دیسکی؛ mount مستقل |
| reports | renderer قدیمی و route اسناد: `artifacts/reports` نسبت به cwd | خارج از runtime_dir؛ cwd/mount مستقل یا مسیر صریح لازم است |
| خروجی pluginها | `output/plugins/*` یا config یا `output_path/output_dir` ورودی | runtime_dir آن‌ها را محصور نمی‌کند؛ محدودسازی filesystem در سطح OS لازم است |
| history | `_history` و `RequestHistoryService` | فقط حافظه؛ اتصال request به پروژه جای persistence رکورد کامل نیست |
| feedback/proposals | collectorهای هر service و `record['feedback']` | فقط حافظه؛ وزن اعمال‌شده جداگانه persistence دارد |
| plugin state | hardcode در `OrchestratorService`: `config/plugin_state.json` | مستقل از runtime_dir؛ مسیر قابل تنظیم لازم است |
| plugin config و backup | دو resolver در `orchestrator/plugin_config_store.py` و `plugins/_shared/plugin_config.py`؛ env/cwd/package defaults | process-wide env/cwd؛ directory مستقل در زمان راه‌اندازی |
| weights | `OrchestratorServiceConfig.weights_path`؛ پیش‌فرض `weights/router_weights.json` | مستقل از runtime_dir؛ override صریح از قبل موجود است |
| connector registry | cache در `request.app.state.connector_registry` با کلید هویت registry | به همان process/app محدود؛ service resolver به‌تنهایی همه مسیرهای config را ایزوله نمی‌کند |
| cache داده | `RuntimePaths.cache` و MCP artifact cache؛ cache احتمالی dependency/kernel | موجودی مسیرها/حافظه و حالت فعال در گزارش نهایی؛ cache مشترک خارجی بدون namespace مجاز نیست |
| اتصال/LLM و flagها | plugin config/env و برخی resolverهای اجرای query | process-wide؛ تغییر env در حین درخواست ممنوع |

## رویکردها و انتخاب فنی پیشنهادی

۱. بازنویسی همه pluginها و resolverها برای چند context در یک فرایند: هزینه و سطح تغییر زیاد؛ برای این انتشار انتخاب نمی‌شود.

۲. افزودن service resolver بدون اصلاح محیط و مسیرهای plugin: جداسازی ناقص؛ مبنای ادعای tenant safety نمی‌شود.

۳. **فرایند/کانتینر مستقل برای هر context مورد اعتماد میزبان**، همراه auth/policy hook کوچک و transport یکپارچه: انتخاب پیشنهادی. environment ثابت هنگام startup، مسیرهای مستقل و آزمون concurrent subprocess؛ نیازی به بازنویسی pipeline نیست.

فرایند مستقل به‌تنهایی sandbox امنیتی نیست: کانتینر/UID و mountهای مجزا، عدم دسترسی به داده و secrets context دیگر، root فایل‌های مجاز و سیاست egress الزامی‌اند. تغییر cwd صرفاً مسیرهای نسبی را جدا می‌کند و جلوی مسیر مطلق ورودی یا اتصال به سرویس خارجی را نمی‌گیرد. یک worker باید تنها یک context را نگه دارد؛ چند worker نویسنده روی یک directory بدون هماهنگی پشتیبانی‌شده نیست. میزبان باید route هر نشست را به context معتبر خودش نگاشت کند؛ header ارسالی مرورگر مبنای این نگاشت نیست.

## طراحی اتصال فرانت‌اند

- همان React/Vite/Leaflet، همان صفحه و همه پنل‌ها؛ هیچ رابط جایگزین محدود ساخته نمی‌شود.
- runtime configuration قبل از mount توسط میزبان: base URL نسبی یا مطلق معتبر، hook async برای header درخواست/CSRF، hook رویداد auth و policy قابلیت‌ها. نام API دقیق در برنامه آمده است.
- پیش‌فرض production مسیر نسبی؛ Vite dev proxy یا نمونه localhost صریح برای توسعه. `VITE_API_KEY` حذف می‌شود و هنگام build با این متغیر تنظیم‌شده، build باید با پیام فاقد مقدار secret شکست بخورد؛ کلید فقط بین gateway و backend است.
- همه JSON، FormData، preview و فایل از transport مشترک با `credentials: include` عبور می‌کنند. تنظیم header نباید روی origin خارج از API اعمال شود. لینک artifact از داده نامطمئن نباید credential را به میزبان دیگری بفرستد.
- پاسخ 401/403 خطای نوع‌دار و callback میزبان می‌دهد؛ client خودش redirect/reload نمی‌کند، روی خطای mutating request retry خودکار ندارد. خطای callback نیز نباید خطای اصلی را پنهان کند. کاربر متن انگلیسی می‌بیند و state کارش حفظ می‌شود.
- فایل: مسیر header-aware برای دریافت باینری؛ sink مبتنی بر stream در صورت پشتیبانی مرورگر/میزبان، و fallback محدود و مستند برای Blob. انتقال بزرگ نباید بی‌قید در حافظه بارگذاری شود. preview HTML خروجی نباید به HTML فعال هم‌origin و دارای دسترسی به نشست تبدیل شود؛ sandbox بدون script یا نمایش به‌عنوان دانلود.
- progress/cancel تنها در حد موجود اعلام می‌شود: request معمولی تا دریافت پاسخ باز است؛ abort انتقال به معنی توقف محاسبه سمت سرور نیست.

## backend و سیاست میزبان

- `create_app` یک dependency اختیاری auth و یک dependency اختیاری policy برای routerهای غیرعمومی بپذیرد. ترتیب حفاظت: `require_api_key` موجود، سپس auth میزبان، سپس policy میزبان؛ تزریق auth هرگز کلید تنظیم‌شده سرور را دور نمی‌زند. در نبود کلید، dependency قبلی no-op است و auth میزبان همچنان لازم اجرا می‌شود. dependency میزبان باید identity را سمت سرور اعتبارسنجی کند؛ hook یک کتابخانه login نیست.
- self-hosted بدون hook همان رفتار پیشین را حفظ می‌کند: کلید مشترک سمت سرور اختیاری است؛ backend باز فقط loopback/شبکه مورد اعتماد. فرانت‌اند self-hosted کلید build-time نمی‌گیرد و برای کلید از proxy محلی استفاده می‌کند.
- عملیات settings/config/plugin toggle/weights و proposal apply و smoke-test با policy سمت سرور قابل منع هستند؛ route-level deny قبل از side effect آزموده می‌شود. allowlist plugin/module در worker و policy اتصال برای عملیات خطرناک از مسیر query هم لازم است؛ مخفی‌کردن دکمه مرز امنیتی نیست.
- `/` و `/health` برای liveness سازگار می‌مانند؛ gateway عمومی می‌تواند health را فیلتر کند. درباره اطلاعات health و دسترسی مستقیم به `/docs` و `/openapi.json` صریح مستند می‌شود.
- مرز redaction مبتنی بر schema/allowlist صریح فیلدهای عمومی است؛ تشخیص نام credential به‌تنهایی تضمین نیست. config ناشناخته فقط metadata امن می‌دهد و read/write محتوای آن از API منع می‌شود؛ پنل با توضیح انگلیسی باقی می‌ماند. برای schema شناخته‌شده، parsed و YAML نمایشی از فیلدهای عمومی تولید می‌شوند؛ raw فایل، comment و example خام هیچ‌گاه بازگردانده نمی‌شوند. فیلد URL تنها با sanitization ساختاری و بدون userinfo/query/fragment حساس نمایش داده می‌شود. payload write فقط مسیرهای عمومی مجاز را می‌پذیرد و secretها روی سرور حفظ می‌شوند؛ ویرایش YAML عمومی full-file replacement نیست. خطای parser و upstream به پیام عمومی انگلیسی تبدیل می‌شود، نه exception خام. این محدودیت و تغییر قرارداد از 0.7.0 صریح مستند می‌شود.
- `plugin_state_path` افزایشی و صریح؛ وزن‌ها مسیر قابل تنظیم دارند. برای hosted profile، manifest startup همه مسیرها را مشخص می‌کند. مسیر پیش‌فرض self-hosted بدون migration خودکار تغییر نمی‌کند.
- persistence اختیاری و versioned برای history و feedback، زیر context root با نوشتن اتمیک و lock؛ default حافظه‌ای self-hosted سازگار می‌ماند. بازیابی restart شامل رکورد، خروجی و feedback است؛ collector/proposalهای موقتی که بازیابی نمی‌شوند صریح گزارش می‌شوند. داده غیرقابل serialization و فایل خراب باید خطای روشن داشته باشد، بدون گم‌شدن خاموش داده.

## تحویل قرارداد و انتشار

نسخه پیشنهادی پکیج `0.8.0` و قرارداد میزبان `1.0.0` است؛ تخصیص نهایی پس از بررسی tagها/PyPI انجام می‌شود. تغییرات احتمالی breaking: حذف کلید مرورگری، پیش‌فرض base نسبی، config redacted و محدودیت ویرایش secret، انگلیسی‌شدن رابط؛ تمام این موارد در راهنمای مهاجرت 0.7.0 ثبت می‌شوند.

قرارداد تحویل باید برای **تمام exportهای client، تمام routeهای API و تمام پنل‌ها** method/path، body/schema واقعی (حتی `dict[str, Any]` و محدودیت OpenAPI)، خروجی JSON/binary، sync/async، progress/cancel، artifactها، optional dependencies و سیاست دسترسی را ثبت کند. route موجود ولی بدون wrapper، پنل موجود ولی به‌صورت فعلی mount نشده، placeholder تنظیمات و قابلیت پیاده‌نشده از هم متمایزند. registry/OpenAPI فقط بخشی از شواهدند؛ رفتار واقعی router/service نیز مرجع است.

پس از آزمون و بازبینی: طبق `tag-release.yml` و `publish.yml`، نسخه نهایی merged/tagged شود، wheel/sdist به PyPI و archive فرانت‌اند کامل به GitHub Release پیوند بخورند. archive شامل manifest با version، commit، contract و تنظیمات فاقد secret باشد؛ checksum SHA-256 جداگانه و قابل دریافت منتشر شود. digest خود archive در فایل درون خودش قرار نمی‌گیرد. انتشار فقط پس از مشاهده موفقیت Actions، وجود فایل‌های PyPI، تطبیق tag/commit و دانلود و بررسی checksum پذیرفته است. نبود دسترسی، نیاز به تأیید environment یا شکست job یعنی candidate با مانع مشخص؛ هرگز ادعای انتشار موفق نمی‌شود.

## معیار پذیرش

۱. هر درخواست client و فایل تحت cookie/header/CSRF یکسان؛ upload بدون Content-Type دستی؛ 401/403 شامل پاسخ non-JSON، قطع شبکه، abort و انقضای نشست با حفظ کار قبلی.

۲. marker کلید سرویس در build خروجی، JS، localStorage یا URL نیست؛ build حاوی `VITE_API_KEY` رد می‌شود. تمام پنل‌ها و دکمه‌های مجاز در QA مرورگر باقی‌اند؛ UI و خطاهای داخلی انگلیسی‌اند، داده/متن ورودی کاربر ترجمه اجباری نمی‌شود.

۳. دو worker هم‌زمان با شناسه فایل/request یکسان و داده متفاوت: uploads/projects/outputs/reports/history/config/state/weights/feedback/cache نشت نکنند؛ environment والد تغییر نکند. restart با همان volume داده‌های ماندگار را بازگرداند. آزمون منفی دسترسی به مسیر دیگر در sandbox واقعی یا محدودیت اثبات‌نشده صریح ثبت شود.

۴. عدم نمایش محتوای config ناشناخته، allowlist فیلدهای عمومی و redaction URL و YAML/example/parser error، جلوگیری از تخریب secret هنگام edit، و 403 سمت سرور حتی با فراخوانی مستقیم خارج از UI.

۵. فایل بزرگ و binary با تطبیق bytes/hash، range در صورت پشتیبانی واقعی، فایل حذف‌شده/ناشناخته، traversal، HTML preview sandbox و خطای نشست؛ محدودیت حافظه fallback مستند و آزموده.

۶. آزمون‌های قدیمی self-hosted و همه پنل‌ها، lint/build، نصب wheel در venv خارج از checkout، و ساخت/اجرای فرانت‌اند از archive در محیط تمیز. نبود dependency اختیاری نتیجه قابل‌فهم بدهد؛ داشتن dependency به معنی آزمودن سرویس خارجی واقعی نیست.

۷. برای هر اصلاح، شکست assertion واقعی پیش از تغییر و موفقیت پس از آن ثبت شود. شکست نصب/collection آزمون Red نیست. نتایج واقعی و آزمون‌های اجرا‌نشده در گزارش نهایی از هم جدا باشند.

## نتایج اولیه محیط

- `npm ci`: موفق؛ ۱۴۸ package نصب شد. audit نصب ۸ آسیب‌پذیری گزارش کرد؛ تحلیل advisory و اصلاح ضروری هنوز انجام نشده است.
- `npm run build`: موفق؛ baseline فقط، artifact انتشار محسوب نمی‌شود. warning ترکیب import ایستا/پویا در client وجود دارد.
- اجرای منتخب pytest: collection error به دلیل نبود `fastapi` و `geochat_kernel` در Python سیستم؛ هیچ نتیجه passing backend یا Red ثبت نشده است.
- Node `24.20.0`، npm `9.2.0`، Python `3.12.3`؛ workflow CI فعلی Python 3.11 و Node 20 دارد. نسخه Node سازگار با Vite و artifact باید صریح pin و در محیط تمیز آزموده شود.

- `npm run lint`: موفق با صفر error و پنج warning موجود React hooks. `npm audit --omit=dev --json`: صفر آسیب‌پذیری production در زمان بازبینی؛ این نتیجه جای تحلیل وابستگی‌های توسعه یا امنیت کل برنامه نیست.
