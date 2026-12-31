# بازطراحی Frontend و قرارداد میزبان

## وضعیت مأموریت

بازطراحی فرانت بر مبنای نسخهٔ upstream `0.10.2` پیاده‌سازی شده و Gate طراحی، Gate 3.5 و بازبینی امنیت فرانت تأیید شده‌اند. نسخهٔ محصول و بسته‌بندی فرانت `0.10.2` است. رابط کاربر انگلیسی و LTR است.

| وضعیت | نتیجه |
|---|---|
| آماده‌سازی upstream | آماده؛ build، ۸۱ تست واحد، ۶ تست مرورگر و smoke بستهٔ استخراج‌شده پاس شده‌اند |
| اتصال میزبان S3Geo | آماده نیست؛ وابستگی‌های بخش بعد باید در میزبان پیاده‌سازی و آزموده شوند |
| انتشار عمومی artifact | انجام نشده؛ candidate محلی با manifest و checksum ثبت می‌شود |
| استقرار staging/live | انجام نشده؛ به این مأموریت مجوز نداده شده است |

شواهد این run: `npm ci` موفق؛ `npm audit fix` وابستگی‌های آسیب‌پذیر را رفع کرد و audit نهایی ۰ آسیب‌پذیری گزارش کرد؛ `npm run lint` با ۵ هشدار قدیمی در `App.jsx`, `MapStage.jsx`, `WorkbenchDrawer.jsx` و بدون error؛ `npm run build` موفق؛ `.venv/bin/python -m pytest -q` برابر با 3076 passed و 6 skipped؛ smoke آرشیو extraction‌شده با desktop/mobile، CSP و زیرمسیر `/workbench/` موفق.

## طراحی و Gateها

- جهت بصری Cartographic Studio v2 که کاربر پذیرفته بود حفظ شده و جریان‌های adaptive نسخهٔ API `0.10.1` به آن اضافه شده‌اند. بستهٔ انتشار محصول `0.10.2` است.
- Prototype و QA مرورگر: [design-v3.fa.md](../../.planning/design/screens/workbench-v3/design.fa.md) و screenshotهای prototype؛ Design Gate نهایی ACCEPT.
- بازبینی فاز: Gate 3.5 ACCEPT. بازبینی امنیت upstream ACCEPT؛ میزبان هنوز نیازمند اتصال policy و نشست است.
- Spec و plan: `.planning/specs/07-cartographic-workbench-0.10.1.md` و `.planning/plans/08-cartographic-workbench-0.10.1.md`.

## مسیرهای پیاده‌شده

پوستهٔ Projects، Data، Analysis، Map، Results، History و Account به APIهای واقعی upstream وصل است. adaptive submit به capability و دسترسی صریح `analysis-runs.read`, `execute`, `export`, `respond` نیاز دارد؛ cancel جداگانه با `analysis-runs.cancel` gate می‌شود. Clarification، مشاهدهٔ رخدادها، result، artifact، goal revision و conversation preferences پیاده شده‌اند. رشتهٔ QuerySpec برای revision فقط پس از انتخاب capability میزبان و مجوز اجرا پذیرفته می‌شود و validation نهایی با backend است.

تاریخچهٔ حساب عمومی دیگر به‌عنوان history پروژه استفاده نمی‌شود. رابط فقط از callback صریح `host.listHistory({project_id, cursor})` با `scopedHistory === true` استفاده می‌کند. نبود callback با وضعیت unavailable نشان داده می‌شود. عملیات legacy و upload همچنان باید در سرور authorize شوند.

## وابستگی‌های میزبان

1. bootstrap باید identity/session، base URL، CSRF headers، policy و capabilityهای واقعی را در اختیار دهد؛ سیاست‌های unknown/denied مجوز محسوب نمی‌شوند.
2. برای مسیر کامل adaptive، policyهای `analysis-runs.read`, `analysis-runs.execute`, `analysis-runs.export`, `analysis-runs.respond` باید صریحاً true باشند. cancel به key مجزای `analysis-runs.cancel` وابسته است. Backend باید همان دسترسی را مستقل enforce کند.
3. برای تاریخچهٔ scoped، میزبان باید `capabilities.scopedHistory === true` و `listHistory({project_id, cursor})` را با صفحه‌بندی stable و رکوردهای قابل تشخیص `request_id`/`run_id` ارائه کند.
4. Account و lifecycle نیازمند `profile`, `accountUrl`, `signOut` واقعی و invalidation نشست/policy پس از logout یا تغییر حساب است. transport configuration در حال حاضر هنگام load ماژول snapshot می‌شود و reactive session provider ندارد.
5. میزبان باید CSRF را برای درخواست‌های تغییردهنده ارائه و سمت سرور enforce کند. تست provider برای denied/unknown، CSRF، revocation، تغییر کاربر و history ضروری است.
6. Basemap معتبر و attribution از میزبان می‌آیند؛ بدون آن رابط پیام unavailable می‌دهد. geometry برای نقشه تنها با CRSهای دقیق EPSG:4326 پذیرفته می‌شود.
7. detail خام adaptive ممکن است payload داخلی داشته باشد؛ فرانت فقط projection allowlist‌شده را render می‌کند. میزبان production باید gateway/session/action policy و export scope را متصل کند.

جزییات کامل و مسئولیت هر مورد در [host-dependencies.fa.md](host-dependencies.fa.md) آمده است. تغییرات این مأموریت در checkout خواهر S3Geo اعمال نشده‌اند.

## بسته‌بندی و شواهد

`scripts/package_frontend.py` آرشیو جداگانهٔ فرانت را با entrypointهای JS/CSS، hash تک‌تک فایل‌ها، commit، نسخهٔ Python، نسخهٔ فرانت و نسخهٔ adaptive API می‌سازد. روی درخت dirty فقط با `--allow-dirty` candidate می‌سازد و manifest آن `dirty=true` خواهد بود. برای smoke آرشیو پس از extraction از `scripts/verify_frontend_archive.mjs <extracted-dist>` استفاده می‌شود؛ smoke مسیر زیرپوشه‌ای `/workbench/` و CSP آزمایشی را پوشش می‌دهد.

فایل‌های S3Geo، lock میزبان، تنظیمات deploy و سرویس زنده تغییر نکرده‌اند. آماده‌سازی candidate upstream، انتشار artifact، اتصال میزبان و deploy چهار وضعیت جدا هستند.
