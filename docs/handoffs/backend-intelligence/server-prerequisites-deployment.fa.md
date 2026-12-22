# پیش‌نیاز سرور، استقرار و پذیرش نهایی M6

## دامنه و وضعیت

این راهنما استقرار محلی و مسیر پذیرش سرور را پوشش می‌دهد. Docker محلی فقط برای تکرارپذیری و عیب‌یابی است و گواهی پذیرش staging یا production نیست. تا تعیین host، اجرای آزمون روی آن و attestation مورداعتماد، E07/M6 باز می‌ماند.

## پیش‌نیاز نرم‌افزاری

- Linux x86_64 برای worker/process behavior فعلی؛ Python 3.11 در image و Docker Engine/Compose برای مسیر کانتینری.
- فضای persistent برای `/app/var` شامل run database، artifactها، snapshot و فایل‌های runtime.
- دسترسی خروجی HTTPS فقط به providerهای لازم. برای S3-compatible storage، endpoint ParsPack، bucket، دسترسی محدود همان bucket و credentialهای runtime لازم است.
- PostGIS فقط در صورت فعال‌بودن connector مربوط؛ سرویس نمونه در Compose اختیاری است.
- secretها در `.env` محلی صرفاً برای توسعه‌اند. سرور باید secret manager یا سازوکار امن میزبان داشته باشد؛ secret در image، compose file، report یا log قرار نگیرد.

## منابع سخت‌افزاری

اعداد زیر baseline شروع staging هستند و تعهد ظرفیت production محسوب نمی‌شوند:

| مورد | baseline آزمون محلی | نیاز میزبان نهایی |
|---|---:|---|
| CPU | Docker limit برابر ۲ vCPU؛ workload ۲۰-context اجرا شد | baseline اندازه‌گیری‌شدهٔ محلی است؛ برای محیط dev حداقل پیشنهادی ۲ vCPU، staging پیشنهادی ۴ vCPU برای headroom، production تا اجرای روی workload/host واقعی تأییدنشده |
| RAM | Docker limit برابر ۴ GiB؛ اوج RSS پردازش benchmark حدود ۲۶۶ MiB | dev حداقل پیشنهادی ۴ GiB، staging پیشنهادی ۸ GiB؛ production براساس اندازهٔ داده، workerها، cache و آزمون host تعیین شود. RSS پردازش شامل OS و رشد دادهٔ production نیست |
| PID | سقف ۲۵۶ | متناسب با worker count و محدودیت میزبان |
| دیسک | volume مستقل؛ ظرفیت براساس اندازهٔ run/artifact و retention | فضای داده و backup از حجم ورودی، output، نسخه‌ها و retention محاسبه و با alert پایش شود |
| ذخیره‌سازی شیء | در local acceptance لازم نیست | ParsPack/S3-compatible با ACL، TLS، checksum/read-after-write و آزمون outage/restore |

میزبان این اجرای محلی: ۱۳th Gen Intel Core i3-1315U، ۶ هستهٔ فیزیکی/۸ CPU منطقی، ۱۱ GiB RAM گزارش‌شده. کانتینر واقعی ۲٬۰۰۰٬۰۰۰٬۰۰۰ NanoCPU و ۴٬۲۹۴٬۹۶۷٬۲۹۶ بایت RAM limit داشت و health آن healthy شد. روی workload ثبت‌شده: ۲۰ context انتها‌به‌انتها با P50/P95/P99 حدود ۳۰٫۱۳/۳۰٫۵۳/۳۰٫۵۴ ثانیه و ۰ خطا؛ plugin workload GIS با ۰ خطا، زمان ۱۰۲٫۸۴ ثانیه و RSS اوج ۲۷۲٬۱۵۶ KiB اجرا شد. شواهد کامل در [runtime container evidence](../../evaluation/backend-intelligence/M6-runtime-container-v2.json) است. اعداد staging/production بالا تخمین شروع‌اند، نه ظرفیت تأییدشده؛ آن‌ها را با نتیجهٔ میزبان واقعی جایگزین کنید.

## Docker محلی تکرارپذیر

```bash
docker-compose -f docker-compose.m6-local.yml config >/dev/null
docker-compose -f docker-compose.m6-local.yml up --build -d
python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:18000/health", timeout=5).status)'
docker-compose -f docker-compose.m6-local.yml ps
docker-compose -f docker-compose.m6-local.yml down
```

Compose فقط روی loopback پورت `18000` را باز می‌کند، volume با نام M6 جدا دارد و CPU/RAM/PID را محدود می‌کند. volume با `down` حذف نمی‌شود؛ برای پاک‌سازی دادهٔ آزمایشی فقط پس از بررسی، `docker-compose -f docker-compose.m6-local.yml down -v` اجرا شود. هیچ‌یک از این فرمان‌ها روی staging/production اجرا نمی‌شود.

## پذیرش staging و production

1. host، OS/architecture، Docker/Compose version، CPU/RAM/PID limits، فضای آزاد دیسک، mountها و firewall ثبت شود.
2. TLS termination، hostnameهای مجاز، CORS، احراز هویت، secret storage، log redaction و policy دسترسی object storage بازبینی شوند.
3. نصب image/release candidate، health/readiness، API contract، worker lifecycle، provider timeout و S3 read/write/checksum در host هدف آزموده شوند.
4. در حالت shadow، سپس scope محدود، feature flag و kill switch در همان host آزموده شود؛ هیچ auto-act بدون calibration profile معتبر و scope مطابق فعال نشود.
5. backup/snapshot و rollback به نسخهٔ قبلی با runهای جاری، event cursor، artifact و دادهٔ نامعلوم آزموده شود؛ مالک و زمان بازگشت ثبت شوند.
6. بار ۲۰ context، workload GIS هدف و fault campaign روی میزبان انجام شود؛ CPU/RSS/disk/I/O/latency/error rate و محدودیت‌ها ثبت شوند.
7. گزارش‌ها به `release_id` و commit دقیق candidate متصل شوند. attestor مستقل/KMS با کلید مورداعتماد آن‌ها را امضا کند؛ کلید خصوصی به runner یا مخزن داده نشود.
8. `verify_release_candidate` روی همین manifest، host matrix و attestation اجرا شود. همهٔ release targetها باید evidence معتبر داشته باشند.

## موارد وابسته به بیرون

- انتخاب host و hostnameهای staging/production، دسترسی امن و مالک rollback.
- credential/policy نهایی ParsPack در همان host و آزمون bucket واقعی.
- کلید عمومی attestor مورداعتماد و مسیر تولید امضای release candidate.
- مجموعهٔ holdout مستقل جدید برای حداقل ۳۰ نمونه در هر locale؛ دادهٔ M0 فعلی ۱۶ فارسی و ۲۴ انگلیسی دارد و benchmark Jev روی انگلیسی false acceptance نشان داده است.

این موارد معیار پذیرش را حذف نمی‌کنند؛ تا ارائه و آزمون شواهد، release `not_ready` می‌ماند.
