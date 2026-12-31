# وابستگی‌های S3Geo و مسیر مهاجرت — ۱۴ دسامبر ۲۰۲۶

وضعیت: شرح کار و پیشنهاد قرارداد برای جلسهٔ میزبان؛ به معنی پیاده‌سازی، release یا deploy نیست. مبنای کشف و ماتریس در [contract-matrix.fa.md](contract-matrix.fa.md) است. فایل‌های میزبان در این مأموریت تغییر نمی‌کنند.

## مرز مشترک پیشنهادی

قرارداد فعلی `window.__SMART_SPATIAL_HOST__` نسخهٔ مستند `1.0.0` فقط `baseUrl,getHeaders,onAuthError,policy,downloadSink,maxBlobBytes` را transport می‌کند؛ `hostAllows` فعلی unspecified را allow می‌گیرد و reactive نیست. توسعهٔ پیشنهادی باید additive و versioned باشد؛ نسخهٔ پیشنهادی `1.1.0` تا اجرای تست provider و تصویب دوطرفه، **قرارداد فعال محسوب نمی‌شود**. تغییر غیرسازگار schema مستقل نیاز major جدید دارد.

مدل domain مشترک UI شامل profile/branding، نشست، capabilities، upload constraints/readiness، dataset metadata/preview، draft/plan، job، history page، artifact و basemap است. adapter تنها محل ترجمهٔ U/G/V باشد؛ component بین namespaceها سوییچ نکند. actionهای میزبان hookهای واقعی را فراخوانی کنند؛ login یا صف دوم در upstream ساخته نشود. نام hook نهایی در plan پیاده‌سازی تثبیت و با fixture/provider test قفل شود؛ اسم‌های این سند endpoint موجود نیستند.

## قرارداد مصرف‌شده در فرانت 0.10.2 (Adaptive API 0.10.1)

این فرانت قرارداد bootstrap فعلی را version-upgrade نکرده است؛ قابلیت‌های جدید opt-in می‌مانند تا میزبان آن‌ها را با provider test متصل کند:

| ورودی میزبان | رفتار فرانت |
|---|---|
| `capabilities.adaptiveRuns === true` و `policy` | adaptive فقط وقتی در دسترس است که `analysis-runs.read`, `analysis-runs.execute`, `analysis-runs.export`, `analysis-runs.respond` همگی دقیقاً `true` باشند. cancel فقط با `analysis-runs.cancel === true` فعال می‌شود. goal revision نیازمند `capabilities.goalRevisions === true` و execute است؛ preferences نیازمند `capabilities.conversationPreferences === true` و execute است. |
| `capabilities.scopedHistory === true` + `listHistory({project_id, cursor})` | منبع یگانهٔ history؛ پاسخ صفحه باید `items` و `next_cursor` بدهد و هر item با `request_id` یا `run_id` مشخص شود. callback باید owner/project scope را سمت سرور اعمال کند. نبود قابلیت/callback → unavailable؛ درخواست account-wide legacy جایگزین نمی‌شود. |
| `profile`, `accountUrl`, `signOut` | فقط مقدارهای ارائه‌شده توسط bootstrap در Account نمایش/اجرا می‌شوند؛ نبودشان در UI unavailable می‌ماند. اتصال reactive session و account-change هنوز میزبان است. |
| `basemap: {url, attribution}` | لایهٔ base فقط با URL و attribution ارائه‌شده نمایش داده می‌شود. سلامت tile و مجوز CSP باید جداگانه توسط میزبان آزموده شود. |

`policy` و `capabilities` سمت مرورگر صرفاً وضعیت affordance رابط‌اند و ACL نیستند. سرور باید تمام actionها را دوباره authorize کند. `getHeaders` باید CSRF را برای mutationها بفرستد و host gateway باید آن را enforce کند. adapter فعلی در زمان module load ساخته می‌شود؛ rotate/revoke session و policy در طول tab نیازمند integration تکمیلی است.

| شناسه | مسئول و فایل‌های میزبان | موجود / شکاف دقیق | تحویل موردنیاز و معیار پذیرش | مسیر مستقل upstream تا تکمیل |
|---|---|---|---|---|
| H-01 Profile / branding / session | S3Geo؛ `static/workbench-bootstrap.js`، `app.py`، `web.py`، `sessions.py` | `/auth/me` user_id/scopes/csrf دارد؛ bootstrap در شکست همچنان UI را import و notice ثابت می‌سازد؛ session subscription/branding hook ندارد | snapshot و تغییر نشست loading/signed-out/authenticated/expired/forbidden، identity scope، actionهای واقعی sign-in/out/account، return_to محلی معتبر؛ cache no-store؛ یک مرجع اعلان؛ multi-tab/account-change و 401 در حین polling آزمون شود | session gate و states با fixture مشخص؛ legacy نبود session را authenticated حدسی معرفی نکند؛ مستقل به S3Geo redirect نشود |
| H-02 Membership / identity theme | S3Geo؛ `deploy/keycloak`، OIDC و account views | config registrationAllowed=false؛ live realm read-only تأیید نشده؛ unknown mode | mode از disabled/invite/request-access/self-service/unknown با action معتبر؛ تم انگلیسی LTR برای login/recovery/verify/expired؛ OIDC/CSRF/PKCE حفظ؛ SMTP فقط staging مجاز | prototype هویت با برچسب نمونه؛ بدون فرم رمز/ثبت حساب واقعی؛ در unknown بدون CTA ثبت‌نام |
| H-03 Capabilities / readiness | S3Geo؛ `product.py`، `admin_settings.py`، `planning.py`، gateway | V capabilities از settings.llm_api_key استفاده می‌کند ولی gateway provider_settings مؤثر را می‌خواند؛ quota و scope و policy یک projection واحد ندارند | allowed/denied/unknown + reason/code برای connect/edit/delete/plan/run/output/diagnostics؛ effective provider و model/storage quota؛ lifetime صریح، invalidation پس از نشست/تغییر تنظیم؛ cache private و کوتاه با TTL اعلام‌شده | denied و unknown در UI واقعی؛ کاتالوگ خواندنی؛ حفظ self-hosted admin؛ health به readiness تبدیل نشود |
| H-04 Upload contract / metadata | S3Geo؛ `dataset_operations.py,dataset_formats.py,workbench_gateway.py,resources.py` | allowlist و سقف مؤثر سرور موجود ولی runtime UI contract ندارد؛ G metadata raster ناقص؛ empty vector در parser می‌تواند analyzable=true باشد | فرمت/اندازهٔ مؤثر/quota/CSV columns/ZIP rules، read/preview/analyzable و reason، bounds CRS، bands با semantic metadata در صورت وجود؛ validation/upload/processing/ready تمایز؛ unknown بدون صفرسازی | اعتبارسنجی extension و selection؛ نمایش unknown؛ متادیتا به جای تصویر جعل نشود؛ نگاشت تعاملی CSV تا API واقعی غیرفعال |
| H-05 Scientific inputs / plan binding | S3Geo؛ `resources.Submission`، `product.Preview`، `planning.py`، gateway QueryInput | V فقط dataset_ids، operation و distance_m؛ band/roles/CRS/provenance extra=forbid؛ G band_map را نادیده می‌گیرد | schema ورودی صریح و role/band/units/measurement CRS یا capability unsupported؛ index باند 1-based با منشأ؛ plan واقعی از validation_only جدا؛ server validation binding و stale form؛ آزمون NDVI بدون mapping باید fail کند | حذف infer red/nir و اولین فایل؛ guard/payload unit test؛ unsupported hosted اجازهٔ Run علمی ندهد؛ فرم mapping بی‌اثر نباشد |
| H-06 Async submit / observe / idempotency | S3Geo؛ resources و store و worker | V submit 202/status/results موجود؛ G sync پس از ≤25 ثانیه 504 بدون ارسال ID؛ job_public فقط 5 فیلد؛ صف موجود را حفظ کند | اتصال adapter به V موجود یا projection versioned G؛ ID پیش از انتظار؛ snapshot شامل project/input/query/parameter/provenance امن؛ key ثابت retry و 409 changed body؛ no-store؛ polling GET فقط safe و متوقف پس از logout | مدل job/connection جدا؛ adapter V با fixture مشخص؛ G timeout status-unknown بدون auto-resubmit؛ hash URL ID معتبر و scoped |
| H-07 Cancel | S3Geo؛ resources/store/worker | cancel مالکیت‌دار کاربر وجود ندارد؛ DELETE job تنها terminal record را soft-delete می‌کند | در صورت اضافه‌شدن capability، cancel operation مالکیت‌دار با ack و terminal reconciliation و worker توقف واقعی؛ completion race و quota reservation آزمون | دکمهٔ Cancel job فعال نشود؛ Stop observing فقط اتصال را قطع کند و job status تغییر ندهد |
| H-08 History / projects / dataset pagination | S3Geo؛ resources/store/gateway | G requests cap=100 بدون project/time؛ V jobs offset/limit ولی بدون project filter/query/inputs؛ G resources cap=100 و project.requests cap=100 | owner/project scope سمت سرور؛ فیلترهای project/status/time/query با ترتیب tie-breaker پایدار، cursor یا offset تعریف‌شده، has-more/next بدون total حدسی؛ detail شامل زمان UTC/query/input refs/parameters/provenance؛ resource lists هم paging واقعی | حذف fallback پروژهٔ خالی؛ loaded-items search با برچسب؛ history global limited جدا از project؛ generation guard پاسخ دیررس |
| H-09 Raster / basemap | S3Geo؛ dataset_formats/resources/gateway و CSP | V preview.png باند اول، WGS84 و max512 دارد؛ G فقط metadata محدود؛ basemap runtime config ندارد؛ HTTP200 تصویر خطا از tileerror معلوم نیست | metadata bounds با CRS و روش نمایش preview معتبر و sample info؛ provider/attribution/health/fallback مجاز، TTL و CSP allowlist دقیق؛ raster non-analyzable reason؛ خطای تصویری 200 با fixture و smoke انسانی آزمون | نقشه بدون basemap معتبر و پیام صریح؛ vector مستقل؛ raster metadata-only تا adapter و bounds معتبر؛ تعویض کور provider نباشد |
| H-10 Artifacts / downloads | S3Geo sink + upstream transport | transport فقط U/G request outputs/documents/upload file را allow می‌کند؛ sink fallback فقط `/api/spatial/` را می‌پذیرد؛ V jobs files/dataset download موجود | routeهای V دقیق و encode-safe به allowlist/sink مشترک با provider tests اضافه شوند یا G فایل‌ها حفظ شوند؛ artifact metadata type/name/size؛ cache private/no-store و no sniff؛ handed-to-browser disposition صریح | transport موجود دور زده نشود؛ HTML صرفاً download؛ 64MiB fallback و abort حفظ؛ label از نوع واقعی؛ دسترسی arbitrary URL ممنوع |
| H-11 Error envelope | S3Geo API و upstream transport | میزبان detail={code} برای 404/409/429 و بسیاری خطاهای detail string؛ transport عمدتاً status عمومی | code پایدار + safe message یا mapping انگلیسی + field errors + request/job ref + retryability معنادار؛ 401/403/413/415/422/429/503/504/network جدا؛ HTML/stack/internal storage حذف | mapping status امن و شناخته‌شده؛ unknown متن عمومی؛ network نه job failed؛ Retry برای submit نامطمئن مجوز duplicate نباشد |
| H-12 Account / preferences | S3Geo resources/account UI | usage/connections/activity/sessions/tokens APIهای موجود browser-only با CSRF؛ upstream account hooks ندارد؛ preference API مشاهده نشد | URL/action حساب، security/usage/connections و logout واقعی؛ personal-token تخصصی، one-time secret حفظ؛ no-store؛ logout و account-change invalidation | account integration hooks و unavailable state؛ preference محلی غیرحساس و مؤثر؛ draft بدون ذخیرهٔ حساس و user/project scoped |
| H-13 Artifact / shell / routing / CSP | S3Geo؛ frontend.lock.json، fetch-workbench.py، workbench_ui.py، nginx و Dockerfiles؛ upstream package_frontend.py | shell 0.8.0/commit/1.0.0 hardcode و دقیقاً یک JS/یک CSS؛ manifest فعلی فقط inventory/hash؛ bundler base فعلی `/` | entry JS/CSS و chunks explicit، schema version معتبر، all-file hashes؛ نسخه از lock مورداعتماد؛ build base `/workbench/` یا import نسبی آزموده؛ hash route بدون server fallback یا History fallback محدود و امن؛ archive extracted smoke زیر CSP؛ rollback image/digest | candidate dirty=true فقط محلی؛ یک entry حفظ‌شده کم‌ریسک‌تر ولی باز هم commit/version shell نیاز ارتقا؛ URL/hash release حدس زده نشود |

## سیاست دریافت، cache و fallback پیشنهادی

- session، quota، job و history: authenticated same-origin، credentials و CSRF hooks فعلی؛ پاسخ private/no-store. polling backoff محدود و فقط GET، بدون تکرار خودکار mutation. 401 نشست expired، 403 forbidden، network status-unknown؛ این‌ها terminal job نیستند.
- capability/readiness: عمر و revision را provider اعلام کند. تا قرارداد TTL نهایی، تنها snapshot همان نشست، با invalidation در focus/auth change و بعد mutation مرتبط؛ unknown عملیات پرخطر را allow نکند. اعلان readiness تضمین موفقیت اجرا نیست.
- dataset metadata/preview: cache در حافظه scoped به user/project/dataset/version در صورت وجود؛ logout/account change پاک کند؛ version ناموجود به معنی immutable نیست. image URL فقط مسیر مجاز same-origin با احراز هویت؛ bytes/object URL طبق lifecycle revoke شوند.
- draft و layout: draft حساس در حافظهٔ همان نشست تا policy ماندگاری تصویب شود؛ layout غیرحساس می‌تواند محلی باشد. token/password، فایل، geometry و payload کامل در localStorage پیش‌فرض ذخیره نشوند. expired می‌تواند در همان tab کار را نگه دارد؛ logout/تعویض حساب باید پاک کند.
- basemap: config و attribution از میزبان، health و fallback با evidence. سلامت عمومی `/health` یا HTTP200 یک tile کافی نیست. timeout/opaque health با «unknown» نشان داده شود.
- errors: arbitrary message/detail سرور مستقیم render نشود؛ mapping شناخته‌شده انگلیسی، field allowlist و request/job reference امن؛ unknown fallback عمومی. خطای callback میزبان نباید خطای اصلی را بپوشاند.

## نمونه‌های قرارداد موجود و محدودیت انتقال

این نمونه‌ها ساختگیِ مشخص برای تست قراردادند، نه شواهد اجرا در staging:

```json
{
  "project_id": "11111111-1111-4111-8111-111111111111",
  "dataset_ids": ["22222222-2222-4222-8222-222222222222"],
  "query": "Buffer the selected dataset by 250 meters",
  "operation": "buffer",
  "distance_m": 250,
  "idempotency_key": "fixture-submit-1"
}
```

بدنهٔ بالا اکنون به `V POST /analysis-jobs` می‌خورد؛ band_map، roles، provenance یا measurement_crs را نمی‌توان بدون ارتقای schema اضافه کرد. پاسخ 202 موجود فقط شبیه زیر است:

```json
{
  "id": "33333333-3333-4333-8333-333333333333",
  "status": "queued",
  "created_at": "2026-12-14T08:00:00Z",
  "updated_at": "2026-12-14T08:00:00Z",
  "error_code": null
}
```

بنابراین UI فقط با این پاسخ نمی‌تواند query/input/project را پس از refresh بازسازی کند. این اطلاعات باید از detail امن یا projection جدید بیاید؛ query در URL یا global localStorage جایگزین قرارداد نیست.

## ترتیب تحویل و مهاجرت

1. spec/Design Gate upstream با fixtureهای صریح، بدون ادعای آماده‌بودن اتصال میزبان؛ adapter و UI domain از transport فعلی استفاده کنند.
2. S3Geo H-01 تا H-06 و H-08 را روی DB و حساب آزمایشی تکمیل و consumer/provider fixtures را مشترک کند. قابلیت‌های H-07 و mapping علمی تا وجود API deny/unknown باقی بمانند؛ صف دوم ساخته نشود.
3. مسیر legacy `1.0.0` برای self-hosted و مصرف‌کنندهٔ قدیمی حفظ شود. انتخاب نسخه/profile explicit باشد؛ نبود hook جدید به معنی مجوز نامحدود hosted یا حدس endpoint نیست. fixture legacy و جدید هر دو آزمون شوند.
4. H-09 تا H-12 در staging با raster/vector و دو user/project، re-auth و دانلود streaming آزمون شوند. live realm و provider صرفاً با read-only مجاز بررسی و جدا گزارش شوند.
5. upstream build/lint/test/e2e و packaging/archive استخراج‌شده را کامل کند. manifest dirty=true یعنی candidate محلی؛ نسخه، commit و checksum release فقط پس از منبع پاک و انتشار واقعی ثبت شوند.
6. S3Geo H-13: lock معتبر، shell entry inventory، CSP، base، routing و image release را هماهنگ کند؛ rollback به artifact/image قبلی با backend جدید تعریف و smoke شود. bundle استخراج‌شده patch نشود؛ core lock بی‌دلیل هم‌زمان عوض نشود.
7. وضعیت‌ها جدا گزارش شوند: «آماده‌سازی upstream»، «integration میزبان»، «release عمومی»، «deploy staging»، «deploy live». انتشار عمومی/production/فعال‌سازی عضویت در این مأموریت مجوز ندارند.

## پذیرش مشترک و شرط رفع وابستگی

برای بستن هر H، شواهد command، نتیجه، commit و fixture/provider test ثبت شود. موارد مشترک اجباری: دو user و دو project و پاسخ دیررس، بیش از 100 history/resource، timeout پس از submit پذیرفته‌شده، key ثابت retry، refresh job، logout وسط polling/download، 401 در برابر 403/network، raster bounds و analyzable=false، CSV/ZIP نامعتبر و quota، فایل HTML/PDF و fallback manager، tile دارای خطای درون تصویر با HTTP200، lazy chunks و CSP روی archive استخراج‌شده، Back/Forward و 200% zoom. lint/build سبز به‌تنهایی OIDC، SMTP، provider یا live را اثبات نمی‌کند.
