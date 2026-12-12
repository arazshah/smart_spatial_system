# قرارداد اتصال میزبان 1.0.0 — هسته 0.8.0

این قرارداد برای **فرانت‌اند کامل همین ریپو** است. نصب wheel فقط backend را نصب می‌کند؛ برای رابط، archive مستقل فرانت‌اند همان tag و commit را دریافت و SHA-256 آن را بررسی کنید. [ماتریس همه routeها، توابع و پنل‌ها](HOST_API_MATRIX.md)، [schemaهای تکمیلی](HOST_API_SCHEMAS.md)، [مهاجرت](MIGRATION_0_7_TO_0_8.md) و [شواهد آزمون](HOST_INTEGRATION_VALIDATION.md) اجزای تحویل هستند.

## مرز مسئولیت

S3Geo مسئول سایت معرفی، ورود/OIDC، حساب کاربر، فضای شخصی، ACL اشتراک خصوصی، سهمیه مدل مرکزی، ذخیره S3، سوپرادمین و احراز هویت/سهمیه MCP است. هیچ‌یک به هسته اضافه نشده‌اند. `tenant_id`، `user_context`، `metadata`، query و header مرورگر هویت مورد اعتماد نیستند. gateway باید از نشست معتبر خودش context را انتخاب کند و اطلاعات هویتی جعلی مرورگر را حذف کند.

هر context یک worker مستقل و محیط ثابت در startup دارد؛ **service مشترک یا runtime_dir تنها، چندکاربره امن نیست**. فرایند مستقل نیز sandbox نیست: فایل مطلق ورودی، اتصال شبکه و DB و خروجی plugin می‌توانند از cwd خارج شوند. میزبان باید UID/کانتینر و mount خصوصی، root filesystem فقط‌خواندنی، بدون mount داده/secret context دیگر، egress/DB role محدود، resource limit و محدودیت plugin moduleها را اعمال کند. آزمون subprocess این انتشار این کنترل‌های OS را اثبات نمی‌کند.

API خام shared-key را عمومی نکنید؛ فقط gateway احراز‌شده به شبکه خصوصی/loopback worker برسد. secret سرویس تنها در supervisor/gateway/server باقی می‌ماند. `/` و `/health` backend برای liveness عمومی می‌مانند و health اطلاعات عملیاتی دارد؛ gateway عمومی باید آن را حذف/فیلتر کند. `/docs`، `/redoc` و `/openapi.json` احراز هویت داخلی ندارند؛ انتشار یا محدودکردن آن‌ها با gateway است.

## فرانت‌اند و نشست

قبل از اجرای script اصلی workbench، میزبان این object را در **همان origin معتبر خودش** فراهم می‌کند؛ هیچ shared service key در آن نیست:

```js
window.__SMART_SPATIAL_HOST__ = {
  baseUrl: '/api/spatial',
  getHeaders: async ({ method, path }) => {
    // Token comes from the host session's CSRF mechanism, not a service secret.
    return { 'X-CSRF-Token': hostSession.csrfToken };
  },
  onAuthError: ({ status, path }) => hostSession.notifyAuthFailure(status, path),
  policy: {
    'plugins.write': false,
    'plugins.config.read': true,
    'plugins.config.write': false,
    'weights.write': false,
  },
};
```

نمونه بالا pseudocode میزبان است، کتابخانه login هسته نیست. گزینه runtime با `configureApi(...)` نیز موجود است؛ تنظیم اولیه باید قبل از mount انجام شود. تغییر policy در حین اجرا subscription واکنشی UI ایجاد نمی‌کند؛ میزبان در صورت نیاز خودش rerender می‌کند. API_BASE_URL binding جاری است. base نسبی یا URL مطلق http(s) بدون userinfo/query/fragment پذیرفته می‌شود؛ پیش‌فرض base خالی یعنی همان origin. توسعه با `VITE_API_BASE_URL=/api` و proxy Vite به localhost:8000 است. استقرار نهایی از dev server استفاده نکند.

تمام JSON، FormData، config، preview و فایل از transport مشترک با `credentials: include` و `redirect: error` می‌گذرند. CORS cross-origin باید origin دقیق، credentials و CSRF header را بپذیرد؛ مسیر same-origin پیشنهادی است. transport اجازه `X-API-Key` از hook مرورگر نمی‌دهد. `VITE_API_KEY` حذف شده و build با مقدار تنظیم‌شده آن، بدون چاپ مقدار شکست می‌خورد. gateway CSRF را برای mutationها اعتبارسنجی کند؛ خود هسته cookie login/CSRF store ندارد.

401/403 یک `ApiError` نوع‌دار و callback میزبان تولید می‌کند. client redirect/reload یا retry خودکار ندارد. خطای callback خطای اصلی را نمی‌پوشاند. draft و نتیجه قبلی در انقضای نشست query حفظ می‌شوند؛ میزبان باید تجربه ورود خود را طوری بسازد که کاربر بتواند بازگردد. UI خطای عمومی انگلیسی می‌دهد و HTML/exception خام upstream را نمایش نمی‌دهد؛ تشخیص دقیق‌تر با لاگ امن gateway است. خطاهای کاربردی موفق HTTP ممکن است در JSON با status failed بیایند؛ adapter باید HTTP status و payload status را هر دو بخواند.

## دانلود و preview

`downloadOutputFile`, `downloadDocument`, `downloadUpload` و `downloadArtifact` همان auth transport را دارند. فقط مسیرهای فایل شناخته‌شده `/requests/{id}/outputs/files/{filename}`، `/requests/{id}/documents/{filename}` و `/uploads/{id}/file` پذیرفته می‌شوند؛ origin بیرونی، data/blob URL ورودی، traversal و redirect رد می‌شوند. `outputFileUrl` helper فاقد secret است، نه راه bypass auth.

host می‌تواند `downloadSink: async ({response,filename,signal}) => ...` بدهد و stream را به فایل بنویسد؛ مصرف stream و رعایت signal با sink میزبان است. fallback مرورگر chunkها را تا **64 MiB** می‌خواند، حتی بدون Content-Length سقف را اعمال می‌کند و فراتر از آن خطا می‌دهد. object URL پس از دانلود revoke می‌شود. در fallback نام فایل از مسیر endpoint گرفته می‌شود؛ upload ممکن است نام فایل ذخیره‌شده را داشته باشد. فایل‌های بسیار بزرگ نیاز به sink یا stream معتبر gateway دارند. backend upload و JSON preview فعلاً کل فایل را در حافظه می‌خوانند؛ سقف upload/زمان/حافظه را gateway و supervisor اعمال کنند. preview برداری حداکثر ۱۰۰ feature در پاسخ دارد؛ raster preview عمدتاً metadata است.

Generated HTML در frontend اجرا/باز نمی‌شود؛ دکمه document آن را به‌عنوان دانلود octet-stream دریافت می‌کند. preview فعال HTML هم‌origin اضافه نشده است. range باینری backend از FileResponse با 206/416 موجود است؛ client عمومی wrapper جدا برای resumable download ندارد. وجود فایل در filesystem plugin به معنی فایل ثبت‌شده در output endpoint نیست؛ adapter از manifest و routeهای مستند استفاده کند.

## auth/policy سرور

```python
from fastapi import HTTPException, Request
from api.main import create_app

async def authenticate(request: Request):
    # Verify a host-issued identity using trusted server-to-server evidence.
    # Never trust a browser tenant header by itself.
    request.state.identity = await host_adapter.verify(request)

async def authorize(request: Request):
    await host_adapter.authorize(
        request.state.identity,
        request.state.smart_spatial_operation,
        request,
    )

app = create_app(service=private_service,
                 auth_dependency=authenticate,
                 policy_dependency=authorize)
```

`host_adapter` و `private_service` در نمونه متعلق به میزبانند؛ در هسته تعریف نشده‌اند. ترتیب همه routerهای غیرعمومی: `require_api_key` موجود، auth تزریقی، hint عملیات، policy تزریقی. در نبود کلید، dependency قبلی no-op است؛ تزریق auth کلید تنظیم‌شده را دور نمی‌زند. hookها sync/async می‌توانند باشند و با `HTTPException(401/403)` درخواست را پیش از side effect متوقف کنند.

hintها: `query.execute`، `runtime.read`، `plugins.read/write`، `plugins.config.read/write`، `weights.read/write`، `llm.smoke-test`، `data-sources.connect`، `workspace.read/write`. query صریح «system status» همان `runtime.read` است. این hintها **policy کامل اجرای plugin نیستند**؛ host می‌تواند body، مسیر، پارامتر و scope واقعی را بررسی کند. هنگام نصب host policy، اجرای status ناشی از LLM intent غیرصریح با execution context محدود به همان request متوقف می‌شود؛ تنها predicate متنی که پیش از policy طبقه‌بندی شده مجاز است. تنظیمات self-hosted بدون policy رفتار قبلی را حفظ می‌کنند. فقط deny مسیر settings کافی نیست؛ policy باید hint مشترک runtime.read را بررسی کند. برای ابزار خطرناک DB/network/file، allowlist registry و امتیاز OS محدود لازم است؛ راه‌های legacy ممکن است default registry دیگری بسازند، پس registry allowlist به‌تنهایی sandbox محسوب نمی‌شود. فعال/غیرفعال‌بودن UI مجوز سرور نیست.

## config عمومی

raw YAML/comment/example خصوصی به مرورگر برنمی‌گردد. schema عمومی نسخه فعلی برای `buffer_analysis`، `raster_threshold` و `ndvi_calculator` در `api/plugin_public_config.py` allowlist و type/enum صریح دارد. `parsed` و `raw_yaml` نمایشی از آن تولید می‌شوند. سایر pluginها metadata-only و محتوایشان server-managed است؛ پنل باقی می‌ماند و Save غیرفعال می‌شود. افزودن schema عمومی جدید تصمیم امنیتی است، نه inference خودکار از فایل.

PUT فقط patch فیلدهای عمومی مجاز است، نه تعویض کل فایل؛ فیلد خصوصی موجود حفظ می‌شود. حذف فیلد از YAML نمایشی آن را از config سرور حذف نمی‌کند؛ `null` مطابق schema پذیرفته می‌شود. backup داخلی سرور ممکن است secret داشته باشد و باید مانند config اصلی محافظت شود؛ backup path/content در پاسخ عمومی برنمی‌گردد. خطای YAML و upstream عمومی است. runtime و smoke و مسیر system-status از projection مشترک استفاده می‌کنند؛ URL دارای userinfo/query/fragment پوشانده و متن diagnostic داخلی حذف می‌شود. **خروجی‌های قدیمی 0.7.0 از نو scrub نمی‌شوند**؛ اپراتور باید history/output/backup قدیمی را پیش از عرضه عمومی بررسی/مهاجرت و credential افشاشده احتمالی را rotate کند.

## وضعیت و ماندگاری

| وضعیت | کنترل پشتیبانی‌شده | محدودیت |
|---|---|---|
| uploads/projects/outputs | runtime_dir یا overrideهای مستقل | upload/JSON preview memory-bound؛ چند writer process پشتیبانی نمی‌شود |
| history | history_path اختیاری؛ JSON 1.0.0 اتمیک و lock thread | default قدیمی حافظه‌ای؛ max_history_items؛ بدون DB/ACL |
| feedback | در رکورد history، persist پس از submit | collector/proposals زنده پس از restart بازسازی نمی‌شوند؛ feedback ثبت‌شده باقی است |
| weights | weights_path مستقل، save/reload موجود | proposal اعمال‌شده فقط پس از save پایدار است |
| plugin state | plugin_state_path مستقل | فایل lightweight؛ چند writer process هماهنگ نیست |
| plugin config/backup | GEOCHAT_PLUGIN_CONFIG_DIR ثابت هنگام startup | env/cwd process-wide؛ هر request env را تغییر ندهد |
| reports/export plugin | cwd خصوصی؛ config و خروجی path کنترل‌شده | برخی legacy مسیر artifacts/reports و output/plugins دارند؛ absolute path با OS مهار شود |
| cache/MCP artifacts | runtime root و process خصوصی | cache خارجی/DB مشترک به تنظیم namespace/role میزبان نیاز دارد |

`prepare_worker(root)` defaults پکیج را فقط برای فایل‌های غایب در config خصوصی seed می‌کند؛ جایگزینی خودکار config فعلی ندارد. factory `smart_spatial_system.host_worker:create_worker_app` root مطلق، cwd برابر root، config dir خصوصی و auth سرور را الزام می‌کند؛ dotenv مشترک checkout را بار نمی‌کند. نمونه startup در [examples/host_integration](../examples/host_integration/README.md) است. هیچ migration مخرب، حذف داده یا تغییر env حین request انجام نمی‌شود. lock تاریخچه فقط داخل یک process است؛ چند process روی یک history/config directory مجاز نیست.
