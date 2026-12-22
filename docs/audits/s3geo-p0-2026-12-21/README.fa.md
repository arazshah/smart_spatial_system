# ممیزی P0 پروژه S3Geo — گزارش شواهد اولیه

تاریخ: ۱۴۰۵/۰۹/۳۰ (۲۱ دسامبر ۲۰۲۶). دامنه: نسخهٔ فعلی working tree؛ این نسخه شامل تغییرات ثبت‌نشده است. این گزارش **پذیرش نهایی، آزمون صحت علمی، یا بستن Gate نیست**. فقط کد و مستندات محلی خوانده شده‌اند؛ هیچ provider، سرویس بیرونی، پایگاه داده یا کانتینری فراخوانی نشد.

## Snapshot و روش

Repository: `smart_spatial_system`، شاخهٔ `codex/backend-intelligence-m2`، HEAD برابر `ef37ca0764e9527a470a94f4089b99c199f697a8`. هنگام بررسی چندین فایل tracked تغییرکرده و چندین فایل untracked موجود بود، از جمله خود `s3geo/adaptive/` و شواهد M6. بنابراین گزارش به HEAD تنها قابل انتساب نیست. Python میزبان 3.12.3، Linux x86_64؛ محیط `.venv` وجود دارد اما نسخهٔ پکیج‌های نصب‌شده و قابلیت بازتولید آن تأیید نشد. `pyproject.toml:1-15,99-107` از setuptools، نسخهٔ 0.9.0 و CLI `smart-spatial-api` خبر می‌دهد. بستهٔ انتشار مستقل به نام `s3geo` در metadata دیده نشد.

شمارش `python-inventory.csv` از AST و خطوط فیزیکی فایل‌های `.py` در شش پوشه انجام شده است؛ کلاس‌ها و توابع تو در تو نیز محاسبه شده‌اند و تعداد توابع شامل متدهاست. این‌ها LOC منطقی، coverage، قابلیت عملکردی یا تعداد عملیات نیستند. فایل‌های cache، build، virtualenv، frontend، QGIS plugin و مثال‌ها در این شمارش نیستند.

| بخش | فایل Python | خطوط فیزیکی | کلاس AST | تابع AST | نقش مشاهده‌شده |
|---|---:|---:|---:|---:|---|
| `api` | 17 | 2,391 | 11 | 93 | HTTP و router |
| `orchestrator` | 71 | 26,345 | 128 | 721 | registry، planning و اجرا |
| `plugins` | 72 | 41,457 | 8 | 1,085 | عملیات و connector |
| `s3geo` | 5 | 613 | 2 | 15 | facade و namespaceهای عمومی |
| `smart_spatial_system` | 143 | 20,928 | 141 | 720 | application، adaptive، interface و runtime |
| `tests` | 297 | 59,358 | 121 | 3,299 | آزمون‌ها؛ اجرا نشده‌اند |

## یافته‌های تأییدشده

| ID | یافته و شواهد | وضعیت | اثر / اطمینان |
|---|---|---|---|
| F01 | Distribution=`smart_spatial_system` و import=`s3geo`؛ setuptools بسته‌های `api*`, `orchestrator*`, `plugins*`, `smart_spatial_system*`, `s3geo*` را با هم می‌برد (`pyproject.toml:14-15,99-107`). | IMPLEMENTED_STATIC | نصب S3Geo به صورت distribution جداگانه اثبات نمی‌شود؛ بالا |
| F02 | ریشهٔ `s3geo` کلاس‌های planning و executor را از `orchestrator` وارد و `__all__` آن‌ها را بازنشر می‌کند (`s3geo/__init__.py:52-128`). `registry` و `query` نیز همان‌جا تعریف شده‌اند (`:216,:242`). | IMPLEMENTED_STATIC | facade واقعی است اما جداسازی مستقل موتور از package فعلی اثبات نشده؛ بالا |
| F03 | metadata وابستگی‌های اجباری `fastapi`, `uvicorn`, `geopandas`, `httpx`, `geochat-sdk`, `geochat-kernel` را دارد؛ `raster`, `postgis`, `pdf`, `mcp` extras هستند (`pyproject.toml:36-89`). | IMPLEMENTED_STATIC | «SDK قابل نصب بدون FastAPI» در بسته‌بندی فعلی رد می‌شود؛ بالا. اجرای GIS بدون provider نیاز به آزمون مستقل دارد. |
| F04 | رجیستری پلاگین در `orchestrator/capability_registry.py:38,97`، فهرست moduleها در `orchestrator/plugin_modules.py:13` و executor در `orchestrator/planning/dag_executor.py:531` هستند. | IMPLEMENTED_STATIC | زنجیرهٔ ثبت و اجرا وجود دارد؛ پوشش همهٔ عملیات و صحت GIS از نام symbol نتیجه نمی‌شود؛ بالا |
| F05 | `api/main.py:146,211,250-268` برنامهٔ FastAPI و routerها را سرهم می‌کند؛ `docker-compose.yml:13-57` API، frontend و پروفایل اختیاری PostGIS را تعریف می‌کند. | IMPLEMENTED_STATIC | استقرار واقعی از پیکربندی اثبات نمی‌شود؛ بالا |
| F06 | `orchestrator/planning/llm_spec_generator.py` حدود 3,223 خط، `op_catalog.py` حدود 2,613، و `smart_spatial_system/adaptive/controller.py` حدود 2,041 خط دارند (AST inventory). | IMPLEMENTED_STATIC | نقاط بررسی مسئولیت و coupling؛ بزرگی به تنهایی نقص نیست؛ بالا |
| F07 | گزارش فعلی M6، E05 را فاقد outcome نهایی post-policy و profile مورد اعتماد، E07 را نیازمند بازبینی مستقل و میزبان واقعی، و Gate را باز می‌داند (`docs/evaluation/backend-intelligence/M6-progress.fa.md:10-20,41-49`). | DOCUMENTED_ONLY | این وضعیت ثبت‌شده است؛ شواهد artifact در این ممیزی بازاجرا و attestation نشده‌اند؛ بالا برای وضعیت سند، محدود برای نتیجهٔ اجرایی |
| F08 | سند بازبینی M6 نیز تصریح می‌کند خودبازبینی جای بررسی مستقل را نمی‌گیرد (`docs/evaluation/backend-intelligence/M6-review.fa.md:30-37`). | DOCUMENTED_ONLY | هیچ Gate بسته اعلام نمی‌شود؛ بالا |

## معماری فعلی از روی مسیرهای کد

```mermaid
flowchart TD
  Client["Client / SDK"] --> API["api / s3geo facade"]
  API --> App["application / orchestrator"]
  App --> Plan["planning / registry / executor"]
  Plan --> Plugins["plugins و geochat packages"]
  App --> Adaptive["adaptive / stores"]
```

این نمودار **وابستگی سطح ماژول** است؛ به معنی اجرای قطعی همهٔ مسیرها نیست. `s3geo` و API دو ورودی متفاوت به مجموعهٔ مشترک‌اند؛ CLI در `smart_spatial_system/cli.py` تعریف شده است. این ساختار به صورت یک distribution چندبسته‌ای دیده می‌شود. از کد، independence محصول مستقل، کیفیت عددی عملیات و امکان تعویض backend بدون تغییر دامنه هنوز ثابت نشده‌اند.

## مرزهای آزمون و M6

در این ممیزی `Collected=0` و `Executed=0` است؛ `Passed/Failed/Skipped` جدید وجود ندارد. ادعای مستند M6 دربارهٔ ۳۰۵۹ آزمون passed، ۴ skipped و بار ۲۰ context (`M6-progress.fa.md:14-17`) **نتیجهٔ ثبت‌شدهٔ قبلی** است و به این working tree منتسب نشده است. فایل‌های `M6-runtime-container-v2.json` و holdout موجودند ولی provenance اجرای مستقل و وضعیت میزبان خارجی در این بررسی احراز نشد. تست‌هایی که ممکن است فایل، شبکه یا state را تغییر دهند عمداً اجرا نشدند.

| معیار | ارزیابی فعلی | دلیل |
|---|---|---|
| E05 کیفیت نهایی | PENDING | سند فعلی outcome نهایی post-policy و trusted profile را باز می‌داند. |
| E06 آزمون محلی | IMPLEMENTED_NOT_VERIFIED | شواهد قبلی در سند ثبت شده؛ این نسخه اجرا نشده است. |
| E07 بازبینی مستقل | BLOCKED | سند، نبود بازبین مستقل را ثبت می‌کند. |
| E07 میزبان و rollback | BLOCKED | staging/production و attestation واقعی در سند باز هستند. |
| M6 gate | PENDING | هیچ مدرک پذیرش نهایی در این ممیزی تولید نشد. |

## پاسخ به استقلال اجزا

در سطح **بسته‌بندی**، نصب wheel بدون FastAPI ممکن نیست چون dependency اجباری است. API key برای `query()` وابسته به انتخاب client است و مسیر local بدون key در این بررسی اجرا نشده است. PostGIS در Compose اختیاری و raster در packaging extra است؛ این فقط قابلیت پیکربندی را نشان می‌دهد، نه صحت اجرای بدون آن‌ها. امکان اجرای wheel خارج از checkout، GIS آفلاین، plugin خارجی، workflow بدون LLM و adaptive بدون provider همگی `NOT_VERIFIED` هستند. هیچ نتیجهٔ `NOT_IMPLEMENTED` صرفاً از نبود import مستقیم استخراج نشده است.

## محدودهٔ باز و ادامهٔ ممیزی

درخواست سه‌بخشی ۳۳ محور دارد. inventory دقیق فایل‌ها فراهم شده، اما این گزارش **ممیزی کامل ۳۳ محور نیست**. برای نتیجهٔ معتبر هنوز لازم است exportهای ریشه و namespaceها، ماتریس تک‌تک operationها و مسیرهای SDK/API/AI/workflow، import graph و چرخه‌ها، قراردادهای CRS/واحد و golden dataset، storage و auth به تفکیک context، معیارهای منفرد M1 تا M6، نسخهٔ wheel و image، شواهد تاریخچهٔ Git و benchmarkها با محیط اجرا بررسی شوند. هیچ‌یک از این‌ها را با حدس پر نکرده‌ایم. اولویت بررسی بعدی: (۱) snapshot و hash شواهد working tree، (۲) inventory کامل export و operation، (۳) آزمون ایزولهٔ wheel بیرون checkout، (۴) بازبینی صحت عددی GIS، (۵) بررسی مستقل E05 و E07. هر آزمون باید پیش از اجرا از نظر اثر جانبی و اتصال بیرونی وارسی شود.
