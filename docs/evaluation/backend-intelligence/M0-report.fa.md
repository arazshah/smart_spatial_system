# گزارش M0 — خط مبنا و قراردادها

**وضعیت:** تکمیل و تأییدشده در Gate 3.5. **تاریخ:** ۲۰۲۶-۱۲-۱۸. **شاخه:** `codex/backend-intelligence-m0`. **مبنا:** `954493d`، بستهٔ 0.9.0. **وظایف:** A01 و A02. **commitها:** A01=`0cc00fa`؛ A02=`f6d1107`.

## کار انجام‌شده

- A01: مجموعهٔ مرجع نسخه‌دار ۱۲۰ سناریو برای چهار عملیات، هرکدام ۱۰ عادی، ۱۰ مبهم و ۱۰ مرزی/خراب؛ split برابر ۶۰ توسعه، ۲۰ تنظیم و ۴۰ holdout. شناسهٔ قالب منبع مستقل از split و هش مجموعه ثبت شده است. [روش ساخت و حقیقت مرجع](M0-reference-methodology.fa.md) و آزمون نشت خانواده/holdout همراه سناریوی منفی ثبت شده‌اند.
- A01: `evaluate_suite` خروجی را مستقل از runner با حقیقت مرجع مقایسه می‌کند و requirement recall، false acceptance، clarification، repair، latency و هزینه را گزارش می‌دهد. مقدار نامعلوم هزینه به صفر تبدیل نمی‌شود. خطای واقعیِ پذیرفتن پاسخ با الزام حذف‌شده با آزمون Red پیدا و رفع شد.
- A01: مسیرهای واقعی rule، legacy و adaptive روی همهٔ ۱۲۰ سناریو آفلاین اجرا شدند. چهار مسیر rule، LLM، legacy و adaptive روی همان ۶۰ سناریوی توسعه با مدل واقعی Chabokan مقایسه شدند؛ ۴۰ holdout برای تنظیم مدل استفاده نشد. [manifest اجرا](M0-run-manifest.json)، [baseline چهار مسیر](M0-development-baseline.json)، [baseline آفلاین ۱۲۰ مورد](M0-offline-baseline.json) و [پروب‌های LLM](M0-llm-development-probes.json) نسخه‌دارند.
- A02: `ProblemContract`، `RequirementContract`، `AcceptanceContract`، `AcceptanceBinding`، `EvidenceRef` و `OutcomeAssessment` immutable و نسخه‌دار افزوده شدند. `bind_acceptance` معیار را از predicate مسئله می‌سازد و ارجاع داده، روش و خروجی را اجباری می‌کند؛ planner حق جایگزینی متن معیار را ندارد. چهار JSON Schema در `smart_spatial_system/adaptive/schemas/` منتشر و داخل wheel بررسی شدند.
- محیط محلی `.venv` با extras لازم برای آزمون‌ها آماده شد. `.env` و کلیدها در artifact، log، manifest و commit وارد نشده‌اند.

## نتیجهٔ خط مبنا

| مسیر | تعداد روی development | پاسخ درستِ اثبات‌شده | پذیرش غلط | پرسش | recall الزام | هزینهٔ provider |
|---|---:|---:|---:|---:|---:|---|
| rule | ۶۰ | ۰ | ۰ | ۶۰ | ۰ | ۰ در اجرای آفلاین |
| LLM intent | ۶۰ | ۰ | ۰ | ۲۱ | ۰ | نامعلوم؛ API فعلی usage/cost را به این runner نمی‌دهد |
| legacy | ۶۰ | ۰ | ۶ | ۰ | ۰ | ۰ در اجرای آفلاین |
| adaptive | ۶۰ | ۰ | ۰ | ۶۰ | ۰ | ۰ در اجرای آفلاین |

سه مسیر آفلاین روی ۱۲۰ مورد: rule و adaptive هرکدام ۱۲۰ پرسش و صفر پذیرش غلط؛ legacy دارای ۹ پذیرش غلطِ فاقد پوشش قابل اثبات است. «پاسخ درستِ اثبات‌شده = ۰» یعنی مسیرهای فعلی شناسهٔ الزام/شاهد لازم برای گواهی کامل را برنمی‌گردانند، نه اینکه همهٔ محاسبات مکانی آن‌ها قطعاً غلط باشد. LLM در این baseline فقط intent/plan را می‌سنجد و پاسخ علمی تولید نمی‌کند. این شکاف‌ها دلیل اجرای M1 هستند.

## آزمون و بازبینی

- Red معتبر: نبود validator split/manifest، schema قرارداد، اتصال مستقل پذیرش، تشخیص حذف الزام از پاسخ پذیرفته‌شده، معیارهای latency/cost و guard اجرای آفلاین legacy ابتدا به شکست assertion مشخص رسیدند و سپس سبز شدند.
- `OPENAI_API_KEY='' AVALAI_API_KEY='' LLM_API_KEY='' LLM_PLANNING_ENABLED=false .venv/bin/python -m pytest -q`: **۲۸۱۵ passed، ۸ skipped، ۱۰ warning** در اجرای نهایی پس از اصلاحات؛ `ruff check .` پاس است. wheel ساخته شد و هر چهار JSON Schema در آن حضور دارند.
- smoke واقعی مدل `openai/gpt-4o-mini` از Chabokan: HTTP 200 و پاسخ غیرخالی. probeهای توسعه ۶۰ مورد را اجرا کردند و هیچ خطای provider ثبت نشد. `jev` طبق درخواست کاربر به فاز تصمیم‌گیری منتقل شد و برای auto-act فعال نیست.
- بازبینی مستقل اول Gate 3.5: `NEEDS CHANGES` برای دادهٔ مرجع، معیارهای baseline، binding و schema شواهد؛ این موارد اصلاح شدند. بازبینی دوم دو مانعِ metadata اجرا و گزارش مرحله را اعلام کرد؛ [manifest](M0-run-manifest.json) و همین گزارش افزوده شدند. حکم نهایی Gate 3.5: **ACCEPT**، بدون blocker باز A01/A02. بازبینی امنیتی، guard اجرای legacy بدون کلید LLM را درخواست کرد؛ آزمون منفی و guard افزوده و حکم نهایی امنیت **APPROVED** شد.

## محدودیت‌ها و تصمیم‌ها

- مجموعهٔ مرجع کوچک و ساختگی است؛ تنوع آن جای ground truth دادهٔ واقعی را نمی‌گیرد. معیارهای علمی و دامنه‌های تازه در M1 تا M6 آزموده می‌شوند.
- هزینهٔ LLM در runner فعلی نامعلوم است؛ هیچ نرخ یا صفر ساختگی برای آن ثبت نشد. ۴۰ holdout برای انتخاب prompt/threshold به کار نرفت.
- پاسخ `plan_only` مدل، پاسخ پذیرفته‌شده یا موفقیت علمی نیست. وضعیت فنی اجرا، تحقق الزام و اعتبار شاهد جدا خواهند ماند.
- تغییرات محلی frontend و فایل‌های دیگر جلسات محفوظ ماندند. Jev در M0 لازم نیست و در C02/C03 و E05 با قرارداد endpoint معتبر پیگیری می‌شود.

## مرحلهٔ بعد

پس از گذر gate M0، **M1 — صحت تحلیل** با A03 تا A08 آغاز می‌شود: استخراج کامل الزام‌ها و span، اتصال هدف به معیار مستقل، تغییر هدف اتمیک و validatorهای filter/nearest/distance/ranking. پیش از آغاز M1، فایل وضعیت تجمعی به‌روز و برنامهٔ شروع آن اعلام می‌شود.
