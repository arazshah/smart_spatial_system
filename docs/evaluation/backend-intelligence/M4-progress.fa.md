# دفتر پیشرفت M4 — اجرای پایدار، دادهٔ بزرگ و کنترل عملیاتی

**وضعیت نهایی: M4 تکمیل شد و Gate 3.5 پاس شد.** شواهد زیر از آخرین درخت کد و اجرای نهایی ثبت شده‌اند.

## مبنا و دامنه

- برنامهٔ اجرایی: [بستهٔ D](../../superpowers/plans/backend-intelligence/d-runtime-operations.fa.md)
- الزام‌ها: [مشخصات جامع](../../superpowers/specs/2026-12-15-backend-spatial-intelligence-completion.fa.md) و [برنامهٔ مادر](../../superpowers/plans/2026-12-15-backend-spatial-intelligence-completion.fa.md)
- این مرحله روی adapterهای هستهٔ GIS و مسیر legacy کار می‌کند؛ UI یا انتشار/استقرار در دامنه نیست.

## ماتریس D01–D09

| کار | وضعیت پیاده‌سازی | شواهد فعلی | نکتهٔ gate |
|---|---|---|---|
| D01 مرز runtime | انجام شد | version gate، جلوگیری از اجرای attempt تکراری؛ `test_runtime_port_contract.py` | regression کامل در suite نهایی |
| D02 worker و محدودیت منابع | انجام شد | process جدا، timeout، تأیید مرگ پیش از آزادکردن ظرفیت، CPU/RAM fail-closed در غیر POSIX؛ `test_worker_lifecycle.py` | regression کامل در suite نهایی |
| D03 queue، انصاف و admission مشترک | انجام شد | SQLite durable queue، سقف ۵ کار/context، lease/fencing/heartbeat، worker ID یکتا، fairness ۲۰ context؛ legacy `/query` و `/planner/intent` از همان صف و lease استفاده می‌کنند | تست mixed legacy/adaptive و بار محلی سبز؛ ظرفیت production از benchmark محلی نتیجه‌گیری نمی‌شود |
| D04 storage و migration | انجام شد | SQLite/PostgreSQL parity، restore نسخه‌دار و rollback، artifact object store خصوصی و checksum | آزمون واقعی PostgreSQL با dispatcher و worker فرزند در suite نهایی باید سبز بماند |
| D05 مجوز و data policy | انجام شد | مجوز source پیش از resolve و در هر گام، مجوز provider پیش از هر call، revoke، ACL روی مسیرهای detail/events/result/artifact/clarify/revise/cancel/pin؛ projection و residency | بازبینی مستقل امنیتی: **APPROVED**؛ callback `resource_policy` میزبان باید به منبع ACL زنده وصل شود |
| D06 بودجه و هزینه | انجام شد | reserve پیش از provider call، تسویه بر اساس token usage و نرخ نسخه‌دار، هزینهٔ سقفی در نبود usage، fail-closed هنگام سقف پولی و نرخ نامعلوم، بازیابی reservation یتیم فقط پس از تأیید مرگ مالک | تست controller/provider/ledger و crash-after-reserve سبز؛ نرخ‌های حقیقی باید توسط میزبان تزریق شوند |
| D07 replay | انجام شد | manifest محرمانه‌زدایی‌شده، replay محاسباتی روی ورودی pinned بدون تغییر run قبلی | `test_analysis_replay.py` در suite نهایی |
| D08 telemetry | انجام شد | trace امن با correlation، queue wait/throughput، فیلتر payload حساس و metric محدودکاردینالیتی | `test_backend_telemetry.py` در suite نهایی |
| D09 retention/cache | انجام شد | cache وابسته به data/method/plugin/goal/ACL revision؛ GC زیر runner lock مشترک، live refs و pin؛ scope-bound artifacts | `test_retention_and_cache.py` در suite نهایی |

## آزمون‌های متمرکز و بازبینی مستقل

- suite کامل نهایی با PostgreSQL واقعی: **۲۹۷۰ passed، ۷ skipped، ۱۰ warnings**؛ اجرای نهایی این نشست ۱۸۰٫۲۱ ثانیه بود. اجرای مستقل بازبین با همان شمار نتایج ۱۲۰٫۹۴ ثانیه ثبت کرد؛ زمان با بار میزبان تغییر می‌کند.
- skipها فقط به نبود وابستگی اختیاری محیطی مربوط بودند: `mcp` (۳ مورد)، `qgis.core` (۲ مورد)، و `h3` (۲ مورد).
- `.venv/bin/ruff check .` → **All checks passed**؛ `git diff --check` → بدون خطا.
- بازبینی correctness مستقل holistic: **ACCEPT**.
- بازبینی امنیت مستقل: **APPROVED**؛ اتصال `resource_policy` به منبع حقیقت ACL در استقرار میزبان الزامی است.
- آزمون متمرکز نهایی mixed admission، dispatcher، API، بودجه و PostgreSQL: **۴۱ passed، ۲ skipped**.

## شواهد بار محلی

آزمایش در همین محیط توسعه با ۸ CPU گزارش‌شده انجام شد؛ این داده‌ها benchmark محلی هستند و تعهد ظرفیت میزبان تولید نیستند.

| داده | بایت ذخیره‌شده | ثبت | خواندن batch میانی ۱۲۸تایی | پیمایش کامل و شمارش | بیشینهٔ RSS فرایند |
|---:|---:|---:|---:|---:|---:|
| ۱۰۰٬۰۰۰ feature | ۹٬۹۷۷٬۷۸۰ | ۰٫۷۶۳ ثانیه | ۰٫۰۰۴ ثانیه | ۰٫۲۲۷ ثانیه | ۴۷٬۰۵۶ KiB |
| ۱٬۰۰۰٬۰۰۰ feature | ۱۰۱٬۷۷۷٬۷۸۰ | ۷٫۸۸۴ ثانیه | ۰٫۰۰۴ ثانیه | ۲٫۱۴۲ ثانیه | ۴۷٬۸۰۴ KiB |

آزمایش صف: ۲۰ context، سقف ۵ مورد برای هر context؛ ۱۰۰ کار پذیرفته و پردازش شد، ۲۰ درخواستِ ششم با backpressure رد شد، هر ۲۰ context سرویس گرفتند؛ زمان کل ۰٫۴۹۱ ثانیه (حدود ۲۰۳٫۵ عملیات صف/ثانیه در این microbenchmark). آزمون mixed ثابت کرد legacy و adaptive یک lease انحصاری در context به‌اشتراک می‌گذارند.

## دفتر اجرا و اصلاح شکست‌ها

1. آزمون کامل نخست یک regression `dataclasses.asdict` در policy immutable را آشکار کرد؛ `FrozenDict` سازگار با deepcopy اضافه و آزمون policy سبز شد.
2. بازبینی‌ها دو blocker lease را آشکار کردند؛ worker ID یکتا شد، lease تمدیدشده برای ack نگه داشته شد و PostgreSQL از مسیر دو dispatcher/worker فرزند آزموده شد.
3. بازبینی امنیتی نبود enforcement برای provider/source ACL را یافت؛ مجوزها در submit، اجرای گام‌ها، provider call و endpointهای run اعمال و تست شدند.
4. بازبینی correctness اتصال ناقص هزینهٔ مدل و crash-after-reserve را یافت؛ usage، قیمت نسخه‌دار، settlement و recovery محافظه‌کارانه اضافه شد.
5. بازبینی holistic نبود admission مشترک legacy/adaptive را یافت؛ scheduler نوع کار دارد، هر دو مسیر از cap/lease واحد استفاده می‌کنند و API legacy هنگام پر بودن ظرفیت 429 برمی‌گرداند.

## Gate نهایی

- [x] اجرای نهایی کل suite با PostgreSQL واقعی پس از آخرین تغییرات: بدون failure.
- [x] `ruff check .` و `git diff --check` پس از آخرین تغییرات سبز.
- [x] بازبینی correctness holistic برای کل Gate 3.5: ACCEPT؛ بازبینی امنیتی APPROVED.
- [x] برنامهٔ مادر، وضعیت پروژه و این گزارش با همان شواهد نهایی هم‌خوان شدند.

**حکم:** Gate M4 پذیرفته شد. M5 مرحلهٔ بعدی برنامه است؛ آغاز آن در این اجرا انجام نشده است.
