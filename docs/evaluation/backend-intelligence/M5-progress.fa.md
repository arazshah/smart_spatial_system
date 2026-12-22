# دفتر پیشرفت M5 — اتصال دامنه‌های شبکه و رستر

**وضعیت: تکمیل و تأییدشده؛ gate پاس شد.** M5 شامل E01–E04 است؛ E05–E07 در M6 باقی می‌مانند.

## مبنا و دامنه

- برنامهٔ اصلی: [تکمیل هوشمندی مکانی بک‌اند](../../superpowers/plans/2026-12-15-backend-spatial-intelligence-completion.fa.md)
- مشخصات: [الزام‌ها و معیارهای پذیرش](../../superpowers/specs/2026-12-15-backend-spatial-intelligence-completion.fa.md)
- نقشهٔ اجرا: [M0 تا M6](../../superpowers/plans/2026-12-18-backend-spatial-intelligence-execution.fa.md)
- بستهٔ این فاز: [E01 تا E04](../../superpowers/plans/backend-intelligence/e-domains-release.fa.md)
- وابستگی‌های بسته طبق نقشه: M2 و D01؛ وضعیت‌های پیشین در دفتر تجمعی تأییدشده‌اند.
- دامنهٔ M5 فقط E01–E04 است. E05–E07 متعلق به M6 و در این gate ادعای تکمیل نمی‌شوند.

## ماتریس اجرا

| کار | وضعیت | شواهد / ملاحظات |
|---|---|---|
| E01 شبکه | تکمیل | Acceptance مستقل Dijkstra؛ هزینهٔ سفر فقط با وزن صریح و واحد ثانیه؛ پوشش کامل service-area برای هر origin/band/kind و هندسهٔ سازگار؛ no-path ساخت‌یافته. |
| E02 رستر علمی | تکمیل | NDVI/NDMI و آمار باند با pixel shape/count/nodata واقعی، از جمله sentinel صفر؛ lineage و provenance؛ raster coverage/artifact مشترک با vector. |
| E03 آثار جانبی | تکمیل | intent و idempotency، claim اتمیک، receipt و reconciliation بدون replay؛ re-authorization برای scope و artifact؛ مقصد فقط artifact پذیرفته‌شدهٔ همان context. |
| E04 facade و سازگاری | تکمیل | facade مشترک API/library/MCP با عملیات allowlist شده و authorization؛ قرارداد typed error/cursor/version؛ سازگاری خروجی legacy کتابخانه حفظ شد. |

## دفتر اجرا

### دفتر اجرا و اصلاح شکست‌ها

1. baseline مخزن و قراردادهای E01–E04 بررسی و این دفتر پیشرفت قبل از پیاده‌سازی ثبت شد.
2. آزمون اول disconnected-network اشتباهاً snap می‌شد به گرهٔ نزدیک؛ fixture اصلاح شد تا مقصد دقیقاً روی مؤلفهٔ جدا باشد. آزمون بعدی route نزدیک مستقیم ۲۰۰m در برابر مسیر شبکه‌ای مستقل ۴۰۰m را اثبات می‌کند.
3. بررسی کد نشان داد network در preflight همچنان با `network_topology_not_assessed` مسدود بود؛ metadata نسخه‌دار DatasetRegistry و بررسی coverage/direction/unit به preflight متصل شد.
4. validator اولیه فقط geometry/metadata را وارسی می‌کرد؛ آزمون هزینهٔ نادرست اضافه و validator با Dijkstra مستقل اصلاح شد.
5. raster در coverage عمومی هیچ‌وقت satisfied نمی‌شد و artifact به scalar می‌رفت؛ نوع raster به kernel artifact و result envelope وصل شد و coverage raster به شروط grid/CRS/nodata/method مجهز شد.
6. تست‌های اولیهٔ E03/HTTP/API چند ناسازگاری مشخص کردند: صف API keyword-only، خروجی legacy کتابخانه و رفتار resource authorization. facade اصلاح شد و regressionهای قدیمی سبز شدند.
7. اجرای Ruff نخست ۶ مورد ترتیب import یافت؛ همگی اصلاح شدند.
8. بازبینی correctness یک نقص در گروه‌های service area، آمار raster، nodata صفر و schema خطا را یافت؛ validatorها، آزمون‌های منفی و API اصلاح شدند. Correctness نهایی: **ACCEPT**.
9. بازبینی امنیتی blockerهای facade و effect را یافت؛ حذف delegation خام، authorization پیش‌فرض، مجوز زندهٔ artifact مقصد و شرط تعلق hash به artifact پذیرفته‌شدهٔ همان context اعمال شد. Security نهایی: **APPROVED**.

**شواهد نهایی:** suite کامل **۲۹۹۳ passed، ۹ skipped، ۱۰ warning** در ۲۳۹٫۴۲ ثانیه؛ `ruff check .` پاس؛ `git diff --check` پاس. اجرای متمرکز پس از اصلاح امنیتی **۶۰ passed**. Warningها از deprecation در Starlette، pending deprecation در rasterio و georeference fixtureها بودند؛ failure نبود. موارد skipped حفظ شده‌اند و به‌عنوان پاس شمرده نشده‌اند.

## ماتریس الزام‌های M5

| الزام | شواهد M5 |
|---|---|
| R02 | قرارداد versioned API/library/MCP و regression legacy در `test_backend_compatibility_contracts.py` |
| R07 | محاسبهٔ مستقل مسیر و no-path در `test_adaptive_network_analysis.py` |
| R14 | NDVI/NDMI provenance و quality gate در `test_adaptive_scientific_raster.py` |
| R19 | intent/receipt/reconciliation و crash/concurrency در `test_controlled_side_effects.py` |
| R21 | شبکه، graph version/unit/direction/coverage و shortest path در `test_adaptive_network_analysis.py` |
| R22 | provenance شاخص علمی و اتصال raster به goal/coverage/result در `test_adaptive_scientific_raster.py` |
| R24 | scope و احراز هویت facade و قرارداد API در `test_backend_compatibility_contracts.py` و `test_adaptive_api.py` |

## Gate M5

- [x] E01–E04 و آزمون‌های متمرکز و regressionها سبز.
- [x] validatorهای مستقل شبکه و رستر به همراه آزمون‌های شاهد.
- [x] crash-after-effect-before-receipt به reconciliation منتهی شود و replay کور ممکن نباشد.
- [x] سازگاری API/library/MCP و baseline legacy اثبات شود.
- [x] suite کامل و Ruff و diff-check پس از آخرین تغییرات سبز.
- [x] بازبینی مستقل correctness=`ACCEPT` و امنیت=`APPROVED` بدون blocker.
- [x] ماتریس R02/R07/R14/R19/R21/R22/R24 به شواهد آزمون/خروجی پیوند خورده باشد.

**حکم Gate 3.5 / M5: ACCEPT؛ امنیت: APPROVED.** M5 بسته شد. مرحلهٔ بعدی M6 (E05–E07: ارزیابی/calibration مدل، آزمون بار و خرابی، و تحویل/rollout کنترل‌شده) است؛ این گزارش عبور M6 یا فعال‌سازی خودکار مدل را ادعا نمی‌کند.

## تحویل و مرز تغییرات

- کدهای این فاز در adaptive adapters، controller/effects، facade، API transport و MCP host integration پیاده شدند؛ فایل‌های فعلی مصرف‌کنندگان دیگر در workspace حفظ شده‌اند.
- commit ایجاد نشد: workspace از قبل تغییرات نامرتبط و خروجی فازهای قبلی داشت؛ برای جلوگیری از commit ناخواستهٔ فایل‌های دیگر، تغییرات در working tree باقی مانده‌اند.
- هیچ deploy، انتشار package، اتصال provider واقعی یا فعال‌سازی auto-act در دامنهٔ M5 نبود.
