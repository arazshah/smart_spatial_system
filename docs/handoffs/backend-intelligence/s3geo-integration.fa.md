# راهنمای اتصال S3Geo

## facade پایتون

برای استفاده از API عمومی کتابخانه، `import s3geo` کافی است. API ثابت در ریشه و namespaceهای `s3geo.orchestrator`، `s3geo.planning`، `s3geo.adaptive` و `s3geo.storage` در دسترس است. فهرست exportها، قرارداد نسخه و نمونه‌ها در [راهنمای API عمومی S3Geo](../../S3GEO_PUBLIC_API.md) آمده است. Pluginهای پویا را با `s3geo.registry().resolve(name)` پیدا کنید.

## قرارداد مصرف

S3Geo باید از API versioned analysis یا `AnalysisApplication` مجازشده استفاده کند. پاسخ run/result دارای `schema_version` است؛ صفحهٔ event دارای `next_cursor` عددی است. خطاهای شناخته‌شده در `detail.code` و `detail.message` برمی‌گردند.

## احراز هویت و scope

- API/MCP از principal و scope میزبان استفاده می‌کنند؛ header یا body به‌تنهایی مجوز resource نمی‌سازد.
- برای result، event و artifact مجوز export بررسی می‌شود؛ artifact فقط از run پذیرفته‌شده قابل دریافت است.
- مصرف‌کننده باید scope خود را در تمام درخواست‌های یک run حفظ کند و 403 را به عنوان رد دسترسی تفسیر کند.

## خطا و polling

- `202`: run در صف یا در حال اجرا؛ `GET /analysis-runs/{run_id}` را با فاصلهٔ افزایشی poll کنید.
- `429`: صف پر است؛ `Retry-After` رعایت شود.
- `409`: وضعیت یا revision با درخواست سازگار نیست؛ run را دوباره از ابتدا ارسال نکنید.
- event pagination با `after=next_cursor` ادامه می‌یابد.

## rollout

پیش از فعال‌سازی، `release-evidence.fa.md` باید `ready=true` داشته باشد، ماتریس میزبان تأیید شده باشد و kill switch و rollback در محیط هدف آزموده شده باشند. این راهنما به‌تنهایی مجوز انتشار یا استقرار نیست.
