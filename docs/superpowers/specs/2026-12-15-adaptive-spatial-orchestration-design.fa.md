# طراحی پیشنهادی هدایت تطبیقی تحلیل مکانی

Smart Spatial System — Adaptive Spatial Orchestration

| مشخصه | مقدار |
|---|---|
| وضعیت | تأییدشده توسط کاربر؛ دستور شروع پیاده‌سازی در ۲۰۲۶-۱۲-۱۵ ثبت شد؛ rollout و انتشار هنوز تأیید نشده‌اند |
| تاریخ بررسی | ۲۰۲۶-۱۲-۱۵، منطقه زمانی Asia/Tehran |
| نسخه سند | 0.3، ثبت تأیید کاربر بر طراحی نسخه 0.2؛ الزامات طراحی تغییری نکرده‌اند |
| مبنای کد | commit `f76faf99133c50e51c688c1bb8dbc7590b5f5a1d`، پکیج 0.8.0 |
| دامنه این تحویل | فقط طراحی، مقایسه، قراردادها و معیار پذیرش؛ بدون کد، نصب، migration یا تغییر runtime |
| تصمیم انتخاب‌شده توسط کاربر | معماری ترکیبی: قواعد قطعی، مدل تصمیم‌گیری، برنامه‌ریز اختیاری و DAG |
| پیشنهاد این سند | افزودن کنترل‌کنندهٔ پایدار بالای مسیر موجود، با ارزیابی هر مرحله و اصلاح محدود و نسخه‌دار برنامه |
| ارائه‌دهنده نامزد برای ارزیابی | TypeSafe `jev-1.14.0`؛ انتخاب نهایی production تابع آزمون همین پروژه است |

## ۱. مسئله و نتیجه مورد انتظار

سامانه باید پس از هر مرحله بداند چه محصولی ساخته، چه شواهدی دربارهٔ اعتبار آن دارد و آیا ادامهٔ برنامه هنوز به هدف کاربر منتهی می‌شود. در صورت مشکل، باید میان تکرار فنی، بررسی تشخیصی، اصلاح روش، دریافت توضیح و توقف تفاوت بگذارد. تولید فایل یا خروجی غیرخالی نباید تعریف موفقیت باشد.

نمونهٔ هدف: کاربر فاصلهٔ پیاده تا ایستگاه می‌خواهد؛ محاسبهٔ فاصلهٔ مستقیم می‌تواند از نظر تابع و داده موفق باشد، اما شرط معنایی مسئله را برآورده نکند. نسخهٔ جدید باید این اختلاف را تشخیص دهد؛ اگر شبکهٔ مناسب موجود و مجاز است، روش را اصلاح کند، و در غیر این صورت کمبود داده را بیان کند.

اصل طراحی: **هدف و معیار پذیرش مستقل از برنامهٔ اجرایی‌اند؛ برنامه می‌تواند تغییر کند، ولی تغییر هدف به تصمیم صریح کاربر نیاز دارد.**

### معنای عبارت‌های این سند

- «فعلی»: رفتار قابل‌ردیابی در کد مبنا؛ مستند قدیمی به‌تنهایی شاهد رفتار فعلی نیست.
- «پیشنهادی»: قراردادی برای طراحی آینده؛ endpoint، جدول، سرویس و قابلیت موجود محسوب نمی‌شود.
- «پذیرفته»: نتیجه‌ای که کنترل‌های لازم را گذرانده؛ اجرای بدون exception به‌تنهایی کافی نیست.
- «نامعلوم»: شواهد کافی وجود ندارد؛ مقدار نامعلوم نباید به پیش‌فرضی مانند ریسک کم تبدیل شود.
- «خودکار»: در محدودهٔ سیاست معتبر اجرا؛ به معنی اختیار نامحدود مدل نیست.

## ۲. شواهد وضعیت فعلی

| شناسه | مرجع کد یا قرارداد | یافته‌ای که مبنای طراحی است |
|---|---|---|
| B01 | [API query](../../../api/routers/query_planner.py) | `/query` فعلی synchronous است و به facade سرویس متصل می‌شود |
| B02 | [dispatch](../../../smart_spatial_system/application/services/query_execution/direct_query_dispatch.py)، [query service](../../../smart_spatial_system/application/services/query_execution_service.py) | handlerهای اختصاصی پیش از برنامه‌ریزی عمومی؛ در برخی خطاها بازگشت به مسیر قدیمی |
| B03 | [planning execution](../../../smart_spatial_system/application/services/query_execution/planning_execution.py) | generator در API با query و context فراخوانی می‌شود؛ repair و توصیف کامل لایه‌ها مانند wrapper کتابخانه متصل نیست |
| B04 | [کتابخانه s3geo](../../../s3geo/__init__.py) | `query()` توصیف لایه، extent و پیشنهاد CRS را می‌فرستد؛ repair پیش‌فرض یک بار و پارامترهای سخت‌گیرانه دارد |
| B05 | [spec](../../../orchestrator/planning/spec.py)، [planner](../../../orchestrator/planning/planner.py)، [catalog](../../../orchestrator/planning/op_catalog.py) | قراردادهای منطقی و تبدیل قطعی به DAG موجودند؛ `strict_params` خود Planner به‌صورت پیش‌فرض false است |
| B06 | [executor](../../../orchestrator/planning/dag_executor.py) | ترتیب توپولوژیک و اجرای ترتیبی، state حافظه‌ای، trace و fail-fast موجود؛ کنترل‌کنندهٔ تطبیقی پایدار وجود ندارد |
| B07 | [generator](../../../orchestrator/planning/llm_spec_generator.py) | validator و نرمال‌سازی تخصصی، repair پیش از اجرا و تزریق برخی گره‌ها؛ بازخورد عمومی نتیجهٔ اجرا به برنامه‌ریز وجود ندارد |
| B08 | [runner](../../../orchestrator/planning/runner.py)، [kernel adapter](../../../orchestrator/planning/kernel_plan_adapter.py) | طرح kernel ساخته می‌شود؛ اجرای معمول هنوز DAG فعلی است؛ گزینهٔ آزمایشی می‌تواند هر دو مسیر را اجرا کند |
| B09 | [پاسخ برنامه‌ریزی](../../../smart_spatial_system/application/services/query_execution/planning_response.py)، [assembler](../../../orchestrator/response_assembler.py) | envelope مشترک تا حدی متصل است؛ پاسخ برنامه‌ریزی confidence عددی معتبر برای درستی تحلیل ندارد |
| B10 | [history](../../../smart_spatial_system/application/services/request_history_service.py)، [store](../../../smart_spatial_system/infrastructure/history_store.py) | history اختیاری JSON و حافظه وجود دارد؛ جایگزین checkpoint اجرای هر گره نیست |
| B11 | [feedback](../../../smart_spatial_system/application/services/feedback_proposal_service.py)، [weights](../../../orchestrator/weighted_router.py) | بازخورد نیازمند audit_record است و تغییر وزن router نیاز به اعمال دارد؛ یادگیری عمومی برنامه‌ریز نیست |
| B12 | [scientific workflow](../../../smart_spatial_system/application/services/scientific_workflow.py) | امکان‌سنجی مبتنی بر شواهد برای مسیر علمی مشخص وجود دارد؛ پوشش خودکار همهٔ queryها نیست |
| B13 | [قرارداد میزبان](../../HOST_INTEGRATION.md)، [host worker](../../../smart_spatial_system/host_worker.py) | یک context معتبر در هر process؛ auth، ACL و سهمیه مرکزی با میزبان؛ runtime_dir به‌تنهایی sandbox نیست |
| B14 | [report builder](../../../plugins/report_builder.py)، [report spec](../../../orchestrator/planning/report_spec.py) | گزارش ساختاریافته موجود است؛ نبود report_spec می‌تواند پیش‌فرض ملکی را فعال کند |

بررسی این سند، اجرای تازهٔ end-to-end یا بنچمارک مدل نیست. تلاش قبلی اجرای تست‌های مرتبط در Python سیستم با نبود `geochat_kernel` و `geopandas` در collection متوقف شد؛ هیچ ادعای passing یا بهبود اندازه‌گیری‌شده از آن ساخته نمی‌شود.

## ۳. مقایسهٔ جامع ساختار فعلی و پیشنهادی

### ۳.۱. هدف، برنامه و اختیار تصمیم‌گیری

| موضوع | ساختار فعلی و شاهد | ساختار پیشنهادی | تغییر مشخص | علت بهبود | هزینه یا محدودیت |
|---|---|---|---|---|---|
| بیان هدف | هدف و عملیات در QuerySpec کنار هم؛ B05 | GoalSpec نسخه‌دار + QuerySpec اجرایی | تفکیک خواسته از روش | اصلاح روش بدون تغییر خاموش سؤال | قرارداد و نگاشت جدید |
| ابهام مؤثر | تصمیم ممکن است در پارامتر مدل پنهان شود؛ B07 | ثبت ابهام و توقف برای توضیح در موارد مؤثر | intent صریح و منشأ هر شرط | کاهش انتخاب آستانه و معیار ناموجه | گاهی تعامل بیشتر |
| فرض‌ها | metadata اختیاری و defaultهای برخی مسیرها؛ B07 | assumption ثبت‌شده با منشأ و وضعیت پذیرش | unknown از accepted_assumption جدا | نبود داده به حقیقت تبدیل نمی‌شود | پوشش provenance لازم است |
| نقش LLM مولد | تولید spec و گاهی repair پیش از اجرا؛ B03/B07 | پیشنهاد اولیه یا PlanPatch در موارد نیاز | فراخوانی فقط روی وظیفهٔ تولیدی | انعطاف همراه با محدودیت اختیار | هزینه و خطای مدل باقی است |
| نقش مدل تصمیم‌گیری | port تخصصی عمومی وجود ندارد؛ B03 | DecisionProvider برای قضاوت محدود | جایگزینی قضاوت آزاد با گزینه‌های مجاز | قابل‌آزمون‌شدن انتخاب اقدام | گزینه ناقص همچنان مشکل‌ساز است |
| تصمیم نهایی | چند مسیر سرویس و flags؛ B02 | AdaptiveRunController با policy قطعی | یک مرجع تغییر state در مسیر جدید | رفتار قابل‌ردیابی | نیاز به state machine |
| انتخاب قابلیت | Catalog به capability مشخص نگاشت می‌کند؛ B05 | همان Catalog + snapshot فعال و مجاز + قرارداد اجرا | فیلتر قبل و هنگام اجرا | مدل ابزار غیرموجود یا غیرمجاز انتخاب نمی‌کند | snapshot ممکن است stale شود و باید بازبینی شود |
| هویت و مجوز | hooks میزبان و worker مستقل؛ B13 | همان مرز + RunAccessPort و بررسی هر اقدام | auth به مدل یا metadata واگذار نمی‌شود | resume/probe هم در scope می‌مانند | تغییر قرارداد host برای routeهای جدید |

### ۳.۲. داده، اجرا و اصلاح

| موضوع | ساختار فعلی و شاهد | ساختار پیشنهادی | تغییر مشخص | علت بهبود | هزینه یا محدودیت |
|---|---|---|---|---|---|
| شناخت ورودی | API و کتابخانه متفاوت؛ B03/B04 | DataContextService مشترک | پروفایل یکسان پیش از planning | حدس کمتر درباره فیلد، باند و CRS | زمان profiling و بودجه scan |
| ترتیب اجرا | DAG قطعی و loop ترتیبی؛ B06 | همان DAG با مرز اجرای یک مرحله | توقف میان مراحل برای ارزیابی | کشف زودتر خطا | سربار checkpoint |
| اجرای موازی | در Executor فعلی وجود ندارد؛ B06 | نسخه اول یک invocation تطبیقی فعال در context | تصمیم آگاهانه برای ترتیب؛ محدودیت سراسری همهٔ APIها ادعا نمی‌شود | ساده‌شدن اصلاح و بازیابی | شتاب موازی و کنترل ظرفیت مسیرهای قدیمی در دامنه اول نیست |
| تعریف موفقیت گره | عبور callable و trace موفق؛ B06 | execution outcome + acceptance outcome | موفقیت فنی از اعتبار محصول جدا | خطای معنایی پنهان کمتر | evaluator هر خانواده عملیات لازم است |
| خروجی خالی | به تحلیل مقصد وابسته؛ B06/B09 | EMPTY معتبر یا مشکوک بر اساس goal و شواهد | صفر بودن به‌خودی‌خود خطا نیست | جلوگیری از دستکاری معیارها | بعضی موارد نامعلوم باقی می‌مانند |
| اصلاح پس از اجرا | حلقهٔ عمومی ندارد؛ B06/B07 | PlanPatch نسخه‌دار بعد از evidence | اصلاح محدود گره/پارامتر/اتصال | اصلاح قابل‌حسابرسی | پیچیدگی invalidation |
| DAG و چرخه | هر DagPlan یک گراف بدون دور؛ B05/B06 | هر revision همچنان DAG؛ چرخه در controller | گراف اجرایی از workflow کنترل جدا | حفظ مدل موجود | تاریخچه revision باید ذخیره شود |
| retry | عمومی تطبیقی نیست؛ B06 | policy مبتنی بر نوع خطا و idempotency | خطای transient از خطای روش جدا | تکرار مفید و محدود | invocation با اثر نامعلوم قابل تکرار خودکار نیست |
| state اجرا | outputs در حافظه؛ B06 | checkpoint، event و artifact manifest پایدار | بازیابی از آخرین commit معتبر | restart کل تحلیل را لزوماً تکرار نمی‌کند | persistence و reconciliation لازم است |
| استفاده مجدد | در سطح اجرای تطبیقی تعریف نشده؛ B06 | lineage و fingerprint دقیق | حفظ فقط نتایج مستقل معتبر | کاهش محاسبهٔ تکراری | منبع mutable بدون snapshot مانع reuse است |
| اثر جانبی | بعضی پلاگین‌ها فایل یا DB می‌نویسند؛ B13 | طبقه‌بندی pure/read/staged_write/external_write | policy پیش از invocation | جلوگیری از اجرای دوبارهٔ ناخواسته | exactly-once عمومی تضمین نمی‌شود |
| لغو | قطع HTTP معادل توقف plugin نیست؛ B01/B13 | cancel_requested و لغو تعاونی در مرز امن | وضعیت لغو با شواهد تأیید می‌شود | نمایش صادقانه وضعیت | توقف فوری callable مسدودکننده تضمین نمی‌شود |

### ۳.۳. ارزیابی، خروجی و محصول

| موضوع | ساختار فعلی و شاهد | ساختار پیشنهادی | تغییر مشخص | علت بهبود | هزینه یا محدودیت |
|---|---|---|---|---|---|
| کنترل علمی | validatorهای مشخص و مسیر علمی مستقل؛ B07/B12 | hard checks مشترک + method-specific acceptance | شواهد روش در pipeline | کنترل از parsing فراتر می‌رود | صحت همهٔ حوزه‌ها تضمین نمی‌شود |
| معیار پذیرش | پوشش پراکنده؛ B07 | AcceptanceContract مستقل از planner | planner معیار خودش را آسان نمی‌کند | جلوگیری از موفقیت ظاهری | طراحی rubric معتبر لازم است |
| trace | زمان/قابلیت/تعداد و خطا؛ B06 | trace + EvidencePacket + DecisionRecord | ثبت علت قابل‌سنجش ادامه/اصلاح | امکان تحلیل شکست | داده و نگهداری بیشتر |
| confidence | score مسیر عمومی None؛ B09 | خروجی خام provider + semantics + calibration profile | اطمینان مدل از پذیرش علمی جدا | پرهیز از عدد ساختگی | confidence ارائه‌دهندگان هم‌معنی نیست |
| گزارش | OutputSpec/ReportSpec و چند adapter؛ B09/B14 | خروجی از GoalSpec و artifact پذیرفته‌شده | پوشش field و requirement بررسی می‌شود | فایل زیبا جای پاسخ کامل را نمی‌گیرد | generic report تازه نیاز است |
| history و حافظه | رکورد اجرا، نه context مکالمه عمومی؛ B10 | RunStore + clarification و goal revision | ادامهٔ همان run صریح می‌شود | ارجاع به تصمیم قبلی قابل‌ردیابی | حافظهٔ مکالمه آزاد در دامنه اول نیست |
| feedback | audit_record و وزن router؛ B11 | اتصال feedback به goal/decision/plan/evidence | مجموعه داده ارزیابی ساخته می‌شود | آموزش و تنظیم بر شاهد | یادگیری خودکار production فعال نمی‌شود |
| API | query همزمان و statusهای نتیجه؛ B01/B09 | API اجرای پایدار افزایشی | lifecycle از پاسخ نهایی جدا | polling و resume واقعی | تغییر هماهنگ host و client لازم است |
| مسیر قدیمی | fallback محدود NDVI؛ B02 | بدون fallback نامرتبط در adaptive run | failure روشن یا repair هدف‌مند | حفظ معنای سؤال | بعضی درخواست‌ها صریحاً blocked می‌شوند |
| kernel | تبدیل طرح + bridge آزمایشی؛ B08 | یک ExecutionPort روی مسیر معتبر موجود | controller به قرارداد runtime وابسته است | ساخت موتور موازی رخ نمی‌دهد | گسترش upstream ممکن است لازم شود |
| تعویض مدل | client عمدتاً OpenAI-compatible مولد؛ B03 | port مجزای decision و planning | adapter مستقل برای API تخصصی | تعویض provider بدون تغییر GIS | هر تعویض نیاز به ارزیابی دارد |
| سنجش بهبود | تست‌های قابلیت و case study؛ B05/B12 | بنچمارک goal، repair، abstention، هزینه و زمان | مقایسه سه معماری با داده ثابت | ادعای هوشمندی قابل‌اندازه‌گیری | اکنون هیچ برتری عددی ادعا نشده |

## ۴. گزینه‌های معماری و تصمیم

| گزینه | نحوهٔ کار | مناسب برای | محدودیت اصلی | تصمیم این سند |
|---|---|---|---|---|
| الگو/برنامه‌ریز نمادین + Decision Model | نرم‌افزار candidate می‌سازد و مدل انتخاب می‌کند | workflowهای شناخته‌شده | ترکیب باز عملیات نیاز به توسعه برنامه‌ریز دارد | fast path نسخه اول |
| عامل مولد با انتخاب آزاد ابزار | مدل هر بار tool و args می‌سازد | اکتشاف گسترده | تغییر معنای هدف، ارزیابی و اثر جانبی سخت‌تر | به‌عنوان کنترل‌کننده اصلی انتخاب نشده |
| کنترل قطعی + برنامه‌ریز اختیاری + Decision Model | پیشنهاد برنامه از ارزیابی و اجازه اجرا جداست | پروژه حاضر با Catalog/DAG موجود | قرارداد و state بیشتر | گزینه انتخاب‌شده |

«فقط Jev» ممکن است، اگر تولید candidate و استخراج پارامترها را templates، parser و برنامه‌ریز نمادین انجام دهند. Jev جای موتور تولید DAG دلخواه از فضای باز را نمی‌گیرد. مدل مولد در این طرح dependency همیشگی نیست؛ برای سؤال‌های خارج از الگو یا patch ساختاری، به‌صورت کنترل‌شده قابل‌استفاده است.

## ۵. دامنه، فرض‌های طراحی و هماهنگی با ADRها

### در دامنه نسخه اول پیشنهادی

- اجراهای وکتوری فاصله/نزدیک‌ترین همسایه، تبدیل CRS، فیلتر، امتیازدهی و رتبه‌بندی، و گزارش عمومی برای همین زنجیره.
- ارزیابی بعد از هر invocation و پیش از مصرف نتیجه در مرحله بعد؛ هر ارزیابی الزاماً فراخوانی مدل نیست.
- اجرای ترتیبی، plan revision، clarification، checkpoint، retry محدود و لغو تعاونی.
- portهای provider و fixtureهای ارزیابی؛ Jev نامزد اول shadow evaluation.
- قرارداد مشترک API و کتابخانه؛ مسیر جدید opt-in و مستقل از شکل پاسخ قدیمی.

### خارج از دامنه نسخه اول

- اختراع الگوریتم، کد تولیدی، SQL آزاد، دانلود خودسرانه، نصب پلاگین و تغییر تنظیمات سرور توسط مدل.
- نوشتن خارجی در PostGIS یا انتشار نتیجه؛ parallel DAG و microserviceهای جدید.
- مهاجرت خودکار همهٔ workflowهای رستر و علمی، QGIS agent و ابزارهای منفرد MCP به controller.
- حافظهٔ مکالمهٔ عمومی، fine-tuning مدل، آموزش خودکار وزن‌ها و rollout خودکار provider.
- تغییر ریپوی خارجی S3Geo، live، IAM/OIDC، quota مرکزی یا object storage میزبان.

قواعد کلی داده/باند و امکان‌سنجی علمی در قرارداد دیده می‌شوند، اما پذیرش runtime خانوادهٔ رستر تابع مرحلهٔ بعد و evaluator اختصاصی آن است. پوشش آینده با قابلیت موجود اشتباه نمی‌شود.

این طراحی در امتداد [ADR-001](../../ADR-001-single-kernel-pipeline.md)، [ADR-002](../../ADR-002-artifact-based-response.md)، [ADR-004](../../ADR-004-service-oriented-modular-backend.md) و [Kernel/SDK alignment](../../KERNEL_SDK_PRODUCT_ALIGNMENT.md) است: منطق جدید در package لایه‌ای، محاسبات در capability، artifactهای kernel مرجع، facade نازک و backend ماژولار می‌ماند. GoalSpec و RunState کنترل محصول را توصیف می‌کنند؛ نوع رقیب برای `QueryPlan`، `PlanStep`، `GeoArtifact` یا `GeoResponse` تعریف نمی‌شود.

پیشنهاد ذخیره نسخه اول: SQLite خصوصی هر context برای metadata اجرای تطبیقی و فایل‌های خصوصی برای artifactها؛ یک runner فعال در همان context. این پیشنهاد جایگزین storeهای فعلی project/upload/history نیست. scale چند worker روی یک context و PostgreSQL adapter به تصمیم بعدی موکول است. به‌کارگیری فوری موتور workflow توزیع‌شده برای دامنه اول پیشنهاد نمی‌شود.

## ۶. ساختار منطقی پیشنهادی

```mermaid
flowchart TD
    A["API یا کتابخانه"] --> B["RunService و GoalSpec"]
    B --> C["DataContextService و capability snapshot"]
    C --> D["CandidatePlanner: الگو یا مدل مولد اختیاری"]
    D --> E["اعتبارسنجی و DeterministicPlanner"]
    E --> F["PlanRevision: DAG معتبر"]
    F --> G["AdaptiveRunController"]
    G --> H["ExecutionPort: همان Registry و runtime موجود"]
    H --> I["خروجی مرحله و EvidencePacket"]
    I --> J["AcceptanceEvaluator قطعی و معنایی"]
    J --> K["گزینه‌های مجاز؛ DecisionProvider در صورت نیاز"]
    K --> L["PolicyController"]
    L -->|ادامه| G
    L -->|بررسی تشخیصی| H
    L -->|اصلاح محدود| M["PlanPatch validator و invalidation"]
    M --> F
    L -->|نیاز به کاربر| N["clarification پایدار"]
    N --> B
    L -->|پایان| O["Goal coverage و Response projection"]
    P[("RunStore و artifact manifests")] --- G
    P --- I
    P --- M
    P --- O
```

| جزء پیشنهادی | مسئولیت | ورودی اصلی | خروجی اصلی | اختیار ندارد |
|---|---|---|---|---|
| RunService | دریافت، scope، idempotency و lifecycle | درخواست معتبر | run و snapshot آغاز | هویت‌سازی از metadata |
| GoalResolver | تبدیل خواسته به requirementهای قابل بررسی | query و زمینه | GoalSpec و ambiguity | ساختن شرط تأییدشدهٔ خیالی |
| DataContextService | پروفایل داده و provenance | refs مجاز و بودجه | InputSnapshot | حدس قطعی CRS یا سنجنده |
| CandidatePlanner | تولید spec یا گزینهٔ repair | هدف ثابت، snapshot و Catalog | candidateها | اجرا یا تغییر معیار پذیرش |
| PlanValidator | بررسی schema، نقش، نوع، روش، دسترسی و DAG | candidate و goal | revision معتبر یا issues | اغماض در hard requirement |
| ExecutionPort | invocation یک گام و normalization خروجی | step و refs معتبر | artifactها و outcome | تصمیم semantic یا تغییر هدف |
| EvidenceBuilder | اندازه‌گیری و خلاصهٔ قابل‌ارجاع | inputs/outputs/outcome | EvidencePacket | تبدیل نمونه به آمار exact |
| AcceptanceEvaluator | فنی، روشی و پوشش requirement | شواهد و contract ثابت | pass/fail/inconclusive | آسان‌کردن معیار برای planner |
| DecisionService | سؤال‌های اتمی از provider | state محدود و candidateهای مجاز | DecisionRecord پیشنهادی | مستقیم فراخوانی plugin |
| PolicyController | اعمال قواعد و انتخاب نهایی مجاز | checks و judgment و budget | ControllerAction | دورزدن ACL یا الزام goal |
| RunStore | state، revision، event و checkpoint | تغییر versioned | commit اتمیک | ذخیره آرایه بزرگ در رکورد state |
| ResultComposer | پوشش هدف، فایل‌ها و توضیح | artifact پذیرفته‌شده | پاسخ و گزارش | ادعای بدون evidence |

## ۷. قراردادهای دادهٔ پیشنهادی

این بخش شرح schema است، نه کد اجرایی. نام‌ها برای برنامه‌ریزی بعدی پیشنهادی‌اند؛ معنای فیلدها و قواعد اعتبارسنجی بخشی از طراحی است.

### ۷.۱. GoalSpec و AcceptanceContract

| فیلد یا مفهوم | معنی و قاعده |
|---|---|
| goal_id، revision، schema_version | هویت پایدار و نسخهٔ قابل‌ارجاع؛ revision پذیرفته‌شده درجا ویرایش نمی‌شود |
| original_query، language | متن اصلی و زبان؛ ترجمهٔ داخلی جای متن اصلی را نمی‌گیرد |
| requirements | فهرست نیازها با id یکتا، متن/ارجاع به منبع و mandatory یا optional |
| subjects و bindings | نقش داده‌ها مثل candidate_sites و destinations؛ اتصال به refs مجاز و مشخص |
| measurement | نوع فاصله/مساحت، واحد، CRS یا قاعدهٔ انتخاب مستند، حالت سفر و روش مجاز |
| constraints | آستانه، predicate، ordering و limit با provenance هر مقدار |
| output_requirements | داده، ستون، نقشه، گزارش، قالب و الزام‌های تحویل |
| assumptions | مقدار، منشأ، دامنه اثر و یکی از proposed/accepted/rejected؛ unknown مقدار assumption نیست |
| ambiguities | ابهام مؤثر، اثر بر نتیجه و پاسخ لازم از کاربر |
| acceptance_ref | قرارداد پذیرش نسخه‌دار که policy و evaluator به آن استناد می‌کنند |

منشأ مقدار باید یکی از explicit_user، measured_input، documented_method، accepted_assumption یا unresolved باشد. planner نمی‌تواند unresolved را به explicit_user تبدیل کند. شرط روش‌شناختی مهم، مانند فاصله پیاده، نوع باند یا وزن نامشخص مؤثر بر رتبه‌بندی، باید پیش از اجرای وابسته رفع شود. پیش‌فرض عملیاتی مثل engine قابل‌تعویض، وقتی معنای نتیجه را حفظ کند، از این جنس نیست.

AcceptanceContract شامل check_id، requirement_id، نوع hard/soft، evaluator نسخه‌دار، ورودی لازم، معیار pass و رفتار fail/inconclusive است. planner حق حذف hard check یا تبدیل mandatory به optional را ندارد. معیار عددی تخصصی باید از روش مستند یا تصمیم پذیرفته‌شده بیاید؛ آستانهٔ دلخواه مدل الزام علمی نمی‌شود.

تغییر هدف پس از پاسخ کاربر، GoalSpec جدید می‌سازد. تا انجام impact analysis، هیچ نتیجهٔ قبلی خودکار معتبر فرض نمی‌شود؛ ممکن است فقط بخش مستقل آن قابل‌استفاده بماند.

### ۷.۲. InputSnapshot و CapabilityExecutionContract

| قرارداد | محتوا | قاعدهٔ مهم |
|---|---|---|
| InputSnapshot | ref، content hash یا snapshot id، نوع، CRS/واحد/extent، schema، counts، provenance، نسخهٔ profiling | فایل mutable یا query بدون snapshot به‌عنوان immutable معرفی نمی‌شود |
| ProfileMetric | نام اندازه‌گیری، مقدار، روش exact/sampled/unknown، نمونه/پوشش، هزینه و evidence id | نتیجهٔ sampled برای hard check نیازمند scan کامل استفاده نمی‌شود |
| CapabilitySnapshot | capability فعال، نسخه code/config، availability و policy snapshot | پیش از هر invocation وضعیت مجوز و فعال‌بودن دوباره بررسی می‌شود |
| CapabilityExecutionContract | preconditions، semantics، postconditions، effect_class، retry/cache policy، validator refs و resource limits | قابلیت بدون contract تأییدشده در نسخه اول adaptive اجرا نمی‌شود |

ProfileService برای فایل‌های بزرگ ابتدا بررسی محدود و metadata انجام می‌دهد. هر نیاز به scan اضافی یک probe دارای بودجه و رویداد است. نمونه‌گیری صفات به provider پیش‌فرض خاموش است؛ فیلدهای عمومی مجاز و حداقل لازم قابل ارسال‌اند. array کامل، geometry خام، secret و exception خام به مدل فرستاده نمی‌شوند. preview تصویری در نسخه اول لازم نیست.

برای ورودی inline یا منبع بیرونی، snapshot محتوای مصرف‌شده باید پیش از اجرای وابسته در artifact store خصوصی materialize شود؛ hash صرفاً به query یا URL به معنی snapshot داده نیست. در PostGIS می‌توان result layer همان run را snapshot کرد؛ ادعای snapshot تمام پایگاه داده مطرح نیست. اگر materialization در بودجه/سیاست جا نشود، run باید غیرقابل resume/reuse بودن آن dependency را صریح کند و برای اجرای وابسته سیاست محافظه‌کارانه بگیرد.

### ۷.۳. PlanRevision، StepAttempt و EvidencePacket

| قرارداد | فیلدهای اصلی | invariant |
|---|---|---|
| PlanRevision | plan_revision_id، parent، goal_revision، QuerySpec، DagPlan/نگاشت kernel، catalog/config/policy versions، hash و validation result | بعد از پذیرش immutable و بدون cycle |
| StepAttempt | step_id، plan_revision، attempt_id، lease/fencing epoch، input fingerprints، params، timestamps، execution و acceptance outcomes | خروجی attempt قدیمی نمی‌تواند state جدید را commit کند |
| EvidencePacket | observation_id، step_attempt، source artifact refs/hashes، exact و sampled metrics، issues، limits و semantic labels | به revision دقیق متصل است؛ متن منبع خارجی دستور کنترل نیست |
| Assessment | check results، pass/fail/inconclusive، evidence refs، requirement coverage و reason codes | نتیجهٔ inconclusive هم‌ارز pass نیست |

دو outcome مستقل ذخیره می‌شوند: execution_outcome مانند succeeded/failed/unknown، و acceptance_outcome مانند passed/rejected/inconclusive. invocation اجراشده ولی ردشده در lineage می‌ماند و در خروجی نهایی پذیرفته‌شده ظاهر نمی‌شود.

برای nearest: countها و unmatched، CRS/واحد واقعی، field coverage، distance summary، finite-value count، روش geometry/network و source refs بررسی می‌شوند. برای filter: count قبل/بعد، nullها و predicate ثبت می‌شوند؛ حذف همهٔ عوارض فقط علامت بررسی است. برای score: وجود فیلد، نوع factor، وزن، missing policy و score distribution ثبت می‌شود؛ امتیاز یکسان به‌تنهایی خطا نیست. برای report: پوشش requirement و ستون واقعی و artifact ثبت‌شده بررسی می‌شوند.

### ۷.۴. DecisionRequest و DecisionRecord

| قرارداد | فیلدهای اصلی |
|---|---|
| DecisionRequest | task_type، schema/rubric version، goal/plan/observation refs، state محدود، allowed candidates، questionهای مستقل، budget، decision_request_id |
| DecisionRecord | provider، model version، response type، selected candidate، probabilities خام، confidence خام و semantics، calibration_profile، usage، latency، refusal/error، policy action نهایی و evidence refs |

DecisionProvider توضیح تولیدی اجباری ندارد؛ TypeSafe و دیگر decision APIها الزاماً rationale متنی نمی‌دهند. reason code نهایی از check و policy برنامه استخراج می‌شود. هیچ توضیح تولیدی به‌عنوان chain-of-thought واقعی یا اثبات تصمیم ثبت نمی‌شود. نتیجهٔ provider فقط وقتی مصرف می‌شود که goal/plan/observation و allowed-set hash هنوز همان باشند.

### ۷.۵. PlanPatch

| فیلد | قاعده |
|---|---|
| base_revision و evidence_refs | patch باید بر همان revision جاری و مشاهده معتبر باشد |
| edit_set | add/replace/remove step، rebind input یا replace parameter؛ همگی در سطح عملیات Catalog |
| preserved_requirements | فهرست الزام‌های goal که تغییر نمی‌کنند؛ validator مستقل آن را بررسی می‌کند |
| proposed_invalidations | پیشنهاد planner؛ نتیجهٔ نهایی را dependency analysis قطعی تعیین می‌کند |
| expected_effect و checks | اثر موردانتظار و کنترل‌های موجود/اضافی؛ hard check قابل حذف نیست |
| candidate_hash | تشخیص تکرار طرح؛ اصلاح ظاهری نام node، طرح تازه محسوب نمی‌شود |

نسخه اول patch را به بخش اجرا‌نشده یا نتایج ردشده و descendants آن محدود می‌کند. خروجی پذیرفته‌شدهٔ گره مستقل حفظ می‌شود. تغییر graph روی invocation فعال انجام نمی‌شود؛ ابتدا رسیدن به مرز امن، سپس patch. حذف یا جایگزینی گره دارای external side effect، اصلاح خودکار نیست.

### ۷.۶. RunPolicy و GoalCoverage

RunPolicy معتبر در startup یا host injection تعیین می‌شود: scope، capability allowlist، provider allowlist، repair/retry/probe limits، deadline، هزینه و token cap، قواعد assumption، retention و اثر جانبی مجاز. client metadata فقط می‌تواند درخواست محدودتر بدهد و مجوز را افزایش نمی‌دهد.

GoalCoverage برای هر requirement یکی از satisfied، unmet، needs_input، unsupported یا failed و refs شواهد دارد. RunStatus وضعیت اجرای workflow است؛ ArtifactStatus معتبر/قرنطینه/جایگزین‌شده است؛ هیچ‌کدام جای دیگری استفاده نمی‌شوند.

## ۸. چرخهٔ اجرا و جدول تصمیم

### ۸.۱. توالی کامل

۱. احراز scope و اعتبار payload؛ ایجاد run پایدار با id سروری و کلید idempotency در همان context.

۲. حل refs از مسیر loader/connector موجود؛ ساخت InputSnapshot و کشف ambiguity مؤثر. در نبود اطلاعات لازم، waiting_for_input پیش از محاسبهٔ وابسته.

۳. ساخت GoalSpec و AcceptanceContract؛ انتخاب workflow شناخته‌شده یا فراخوانی PlanningProvider مجاز. برای اهداف خارج از دامنه و نبود planner، نتیجه unsupported یا نیازمند توضیح است.

۴. validation سخت‌گیرانه، اتصال تنها به قابلیت فعال و مجاز، انتخاب قطعی method و ساخت PlanRevision. یک compiler/runtime authority در هر run.

۵. انتخاب گره آماده با ترتیب توپولوژیک پایدار. ثبت StepAttempt running پیش از invocation، اجرای یک مرحله از ExecutionPort و تولید artifact staging.

۶. ثبت artifact و شواهد و ارزیابی قطعی. مصرف نتیجه توسط downstream فقط بعد از commit وضعیت accepted.

۷. اگر تصمیم کاملاً با قواعد قابل‌تعیین است، بدون مدل ادامه/توقف. اگر ابهام معنایی محدود باقی است، سؤال اتمی از DecisionProvider و سپس policy check.

۸. ادامه، probe، retry، patch، waiting_for_input یا پایان. همهٔ انتخاب‌ها با revision و evidence ثبت می‌شوند.

۹. ارزیابی نهایی GoalCoverage؛ تولید report عمومی از artifact پذیرفته‌شده، ثبت manifest خروجی و projection API. نثر اختیاری فقط بر همین facts متکی است.

### ۸.۲. اقدام مجاز در برابر شواهد

| وضعیت مشاهده‌شده | اقدام پایه | اختیار مدل | اقدام ممنوع |
|---|---|---|---|
| hard check رد شده | block consumption؛ تشخیص یا repair مشخص | انتخاب میان repairهای مجاز در صورت ابهام | اعلام pass به اتکای confidence |
| همه checks لازم پاس و ابهام معنایی وجود ندارد | CONTINUE؛ بدون مدل | لازم نیست | فراخوانی اجباری مدل بعد از هر گره |
| خروجی صفر با پوشش و predicate معتبر | CONTINUE یا FINISH طبق goal | کمک محدود اگر معنای سؤال مبهم است | افزایش threshold برای پرشدن خروجی |
| خروجی صفر با CRS نامعلوم | PROBE metadata یا ASK_USER | حدس CRS شواهد معتبر نمی‌سازد | نسبت‌دادن CRS از روی شهر یا bbox تنها |
| فاصله هندسی در هدف پیاده | PATCH_PLAN فقط با شبکه معتبر یا ASK_USER | ارزیابی mismatch و گزینهٔ مناسب | تغییر خاموش walking به straight-line |
| timeout/429/read transient | RETRY محدود با backoff اگر idempotent | معمولاً لازم نیست | retry نامحدود |
| 401/403 provider یا منبع | BLOCK یا انتخاب provider ازپیش‌مجاز با ارزیابی معتبر | credentials را تغییر نمی‌دهد | دورزدن مجوز یا درخواست مخفی شبکه |
| باند/فیلد لازم وجود ندارد | ASK_USER یا unmet/unsupported | انتخاب مسیر واقعی جایگزین با حفظ goal | اختراع فیلد یا default علمی |
| اعتماد تصمیم پایین یا گزینه نامناسب | PROBE/ASK_USER/BLOCK | abstain الزامی در فضای جواب | انتخاب اجباری گزینهٔ اول |
| هزینه یا repair limit تمام شده | finalizing partial فقط با نتایج معتبر مفید و policy goal؛ وگرنه blocked | افزایش بودجه مجاز نیست | شروع عملیات تازه با بودجه نامعلوم |
| نتیجه اثر جانبی نامعلوم | blocked با reconciliation | به operator ارجاع می‌دهد | تکرار خودکار external write |

FINISH یک پیشنهاد است؛ فقط FinalAcceptance می‌تواند run را موفق اعلام کند. PROBE نیز باید یک capability مجاز و ثبت‌شده یا خواندن metadata داخلی مستند باشد، نه shell/SQL آزاد.

## ۹. ماشین حالت، کنترل هم‌زمانی و حدود اجرا

| حالت داخلی پیشنهادی | شرط ورود | خروج مجاز و شرط |
|---|---|---|
| queued | درخواست و initial event اتمیک ذخیره شده‌اند | profiling توسط runner دارای lease |
| profiling | حل و شناخت داده | planning یا waiting_for_input یا blocked/failed |
| waiting_for_input | سؤال روشن و requirements وابسته ذخیره شده‌اند | profiling/planning پس از clarification معتبر و goal revision جدید |
| planning | candidate یا patch لازم است | running پس از validation یا blocked/failed/waiting_for_input |
| running | invocation یکتا فعال است | evaluating پس از خروج؛ یا reconciliation در crash |
| evaluating | evidence و acceptance در حال commit است | running، repairing، waiting_for_input، finalizing یا blocked/failed |
| repairing | patch پیشنهادی روی base جاری بررسی می‌شود | planning/running با revision جدید یا blocked/failed |
| finalizing | execution لازم پایان یافته و پوشش هدف بررسی می‌شود | succeeded، partially_succeeded، failed یا blocked |
| cancel_requested | درخواست لغو پایدار و owner از آن آگاه است | cancelled فقط پس از نبود invocation/اثر نامعلوم؛ یا blocked برای reconciliation؛ terminal قبلی تغییر نمی‌کند |
| succeeded / partially_succeeded / failed / blocked / cancelled | نتیجهٔ نهایی همراه reason و coverage | immutable؛ retry کامل یک run جدید با parent_run_id می‌سازد |

blocked در این سند وضعیت run محصول است، نه status ابزار goal در محیط عامل. blocked با reason و next action ذخیره می‌شود؛ ادامهٔ خودکار ندارد. وضعیت waiting_for_input برای تعامل قابل‌ادامه است و terminal نیست.

نسخه اول یک dispatcher/runner و حداکثر یک invocation **از runهای adaptive** در هر context دارد؛ صف می‌تواند چند run داشته باشد. هنگام waiting_for_input، slot آزاد است. این سقف فقط متعلق به scheduler جدید است و `/query` قدیمی، MCP یا فراخوانی مستقیم کتابخانه را سراسری serialize نمی‌کند. هم‌زیستی تحلیل قدیمی و adaptive مجاز است، ولی مجموع مصرف آن‌ها با محدودیت منابع و سیاست پذیرش میزبان/اپراتور کنترل می‌شود؛ بودجه و تضمین عدم invocation مضاعف این سند به runهای adaptive مربوط است. مسیر قدیمی به قفل سراسری جدید مجهز نمی‌شود و رفتار پیش‌فرض آن تغییر نمی‌کند.

برای هم‌زیستی، ورودی مصرف‌شدهٔ adaptive باید snapshot خصوصی و output آن در namespace اختصاصی run باشد. قابلیت‌های نیازمند مسیر خروجی مشترک یا config مؤثر غیرقابل تثبیت، تا تکمیل adapter در adaptive allowlist قرار نمی‌گیرند. تغییر config/plugin registry مؤثر بر runهای adaptive فعال در همان context، در profile جدید با policy write منع می‌شود؛ operator برای تغییر، پایان یا لغو runها را انتظار می‌کشد. این محدودیت opt-in از host و standalone policy مطالبه می‌شود، نه از درخواست مدل. منابع بیرونی mutable همچنان باید materialize شوند. استقرار می‌تواند contextهای خصوصی جدا برای legacy و adaptive انتخاب کند، ولی جداسازی context شرط اجباری معماری نیست.

طرح scheduler عادلانه و اندازهٔ batch در اختیار پیاده‌ساز است، مشروط به عدم starvation و رعایت budget. چند server process نباید runner یک context را هم‌زمان اجرا کنند؛ قفل مالکیت startup و fencing از commit کهنه جلوگیری می‌کند. آزمون هم‌زمانی باید یک درخواست legacy و یک adaptive در یک context را پوشش دهد: عدم overwrite فایل/مصرف داده mutable، حفظ سقف یک invocation برای adaptive و نداشتن ادعای serialization مسیر قدیمی.

پیشنهاد حدهای اولیهٔ ایمنی برای آزمون، نه SLA تأییدشده: حداکثر ۳ plan patch، ۳ probe و ۲ retry اضافه برای هر گره خواندنی، حداکثر ۲۰ invocation تحلیلی/تشخیصی در run و سقف درخواست مدل قابل‌تنظیم. deadline و سقف هزینه باید در profile استقرار صریح باشند؛ نبود سقف قابل‌اعمال، profile مناسب اجرای تطبیقی عمومی نیست. هزینهٔ رزروشده پیش از request کنترل و usage واقعی پس از پاسخ reconcile می‌شود. provider بدون cap قابل‌اعمال باید با سقف محافظه‌کارانهٔ ورودی/خروجی و quota میزبان محدود شود؛ وعدهٔ عدم overshoot دقیق هزینه داده نمی‌شود.

تکرار plan hash یا یک issue با context یکسان و بدون evidence تازه به blocked/no_progress می‌انجامد. retry انتقال با patch روش شمارنده جدا دارد. خطاهای budget و deadline، نتیجهٔ علمی قبلی را خودکار invalid نمی‌کنند؛ پوشش باقی‌مانده صریح می‌شود.

لغو درخواست HTTP یا timeout مدل، توقف CPU را ثابت نمی‌کند. نسخه اول لغو تعاونی در مرز گره دارد. اگر plugin مسدودکننده هنوز فعال است، cancel_requested باقی می‌ماند و گره بعدی آغاز نمی‌شود. timeout سخت فقط با adapter دارای جداسازی process و آزمون termination قابل‌اعلام است؛ چنین تضمینی در rollout اول برای تمام پلاگین‌ها وجود ندارد.

## ۱۰. ماندگاری، artifact و بازیابی

### ۱۰.۱. مدل ذخیره پیشنهادی

| مجموعه منطقی | داده ذخیره‌شده | قاعده |
|---|---|---|
| runs | state، scope معتبر، goal/current plan، optimistic version، lease/epoch، budgets و idempotency digest | mutation با compare-and-swap |
| goal_revisions | GoalSpec و acceptance refs | immutable |
| plan_revisions | spec، DAG/نگاشت kernel، parent و hash | immutable؛ هر revision از همان engine عبور می‌کند |
| step_attempts | invocation status، fingerprint، execution/acceptance و timestamps | هر attempt یکتا |
| observations / assessments | metrics و evidence refs و check results | metadata محدود، نه arrayهای بزرگ |
| decisions / patches | request/response محدود، provider versions، policy result و edit set | بدون credential و chain-of-thought |
| events | sequence افزایشی، transition و refs | append-only؛ event و state transition در یک transaction |
| artifact_manifests | همان هویت artifactهای kernel + storage reference، hash، scope و lineage | محتوای فایل در store خصوصی؛ metadata قابل‌حسابرسی |
| clarifications | question id، expected revision، پاسخ، actor معتبر و اثر بر goal | درخواست stale رد می‌شود |

SQLite خصوصی با transaction و WAL برای metadata نسخه اول پیشنهاد می‌شود؛ فایل DB زیر context runtime، و artifact staging زیر namespace run/attempt در همان root خصوصی است. این مسیرها از RuntimePaths گسترش‌یافته خواهند آمد و اکنون property موجود محسوب نمی‌شوند. object storage آینده از ArtifactStorePort متصل می‌شود؛ ذخیره S3 میزبان در این مرحله بازنویسی نمی‌شود.

فایل SQLite باید روی filesystem محلی دارای semantics موردنیاز transaction/WAL باشد؛ قراردادن آن روی object store یا filesystem اشتراکی نامعتبر، profile پشتیبانی‌شدهٔ نسخه اول نیست. backup سازگار DB و artifactها با manifest و آزمون restore لازم است و با کپی تصادفی فایل باز اثبات نمی‌شود.

### ۱۰.۲. مرز commit یک گره

ابتدا attempt running پایدار می‌شود؛ plugin نتیجه را در staging متعلق به همان attempt می‌نویسد؛ محتوا close و checksum و manifest آماده می‌شود؛ evaluator اجرا می‌شود؛ سپس refs، outcome، event و وضعیت بعدی در transaction ثبت می‌شوند. فایل و DB یک transaction مشترک ندارند: فایل موجود ولی manifest commit‌نشده orphan است و پس از reconciliation/retention پاک‌سازی می‌شود؛ manifest با فایل غایب یا hash نامعتبر برای resume پذیرفته نمی‌شود. گزارش «سند آماده است» فقط بعد از ثبت manifest معتبر صادر می‌شود.

### ۱۰.۳. بازیابی و تضمین‌ها

| وضعیت هنگام crash | رفتار بازیابی |
|---|---|
| run فقط queued | dispatcher پس از restart آن را می‌بیند؛ صف صرفاً BackgroundTask حافظه‌ای نیست |
| attempt تمام و committed | accepted artifact و fingerprint دوباره اعتبارسنجی؛ گره تکرار نمی‌شود |
| pure/read attempt در حال اجرا و process قبلی قطع‌شدهٔ اثبات‌شده | attempt interrupted؛ retry با input snapshot معتبر و budget مجاز |
| مالک lease رفته ولی callable قبلی ممکن است زنده باشد | اجرای موازی دوباره آغاز نمی‌شود؛ ابتدا مالکیت و توقف فرایند reconcile می‌شود |
| staged_write در فضای خصوصی | بررسی manifest/hash و recovery contract؛ در نبود قطعیت، staging قرنطینه و attempt تازه |
| external_write با نتیجه نامعلوم | blocked/reconciliation_required؛ بدون ادعای exactly-once یا retry خودکار |
| source/config/plugin version تغییر کرده | reuse رد یا نیازمند snapshot قبلی؛ replan/re-execute ثبت‌شده |
| storage خراب یا migration نامعتبر | startup/profile fail روشن؛ بازنشانی خاموش تاریخچه ممنوع |

نسخه اول external_write را در adaptive allowlist نمی‌پذیرد. تولید فایل در staging خصوصی external publication نیست. provenance و content hash محدود به scope همان context است؛ کش سراسری بین کاربران وجود ندارد. replay به معنی بازسازی تصمیم‌های ثبت‌شده بدون فراخوانی مدل/ابزار است؛ اجرای مجدد روی ورودی ثابت فعالیت جدید و لزوماً خروجی بیتی یکسان نیست.

### ۱۰.۴. اعتبار استفاده مجدد و انتخاب نتیجه نهایی

کلید reuse حداقل از hash محتوای ورودی‌ها، capability و نسخهٔ code/config، پارامترهای canonical شامل CRS/واحد/precision/engine، semantics روش و نسخهٔ قرارداد خروجی ساخته می‌شود. جابه‌جایی نام node به‌تنهایی نتیجهٔ نو نمی‌سازد. نتیجهٔ non-deterministic بدون seed/reuse contract و داده بدون snapshot immutable در کش معتبر قرار نمی‌گیرد. goal revision یا acceptance contract تازه، دست‌کم ارزیابی مجدد می‌خواهد؛ اگر ورودی محاسبات یا معنا تغییر کرده، اجرا نیز تازه است. تمام descendants متأثر از تغییر ورودی/پارامتر/روش invalid می‌شوند؛ dependency مستقل و دارای fingerprint یکسان می‌تواند حفظ شود.

انتخاب terminal: succeeded فقط با satisfied بودن تمام نیازهای mandatory و manifest معتبر؛ unmet نیاز اختیاری در warnings ثبت می‌شود. partially_succeeded فقط وقتی بخش معتبر و مفید تحویل داده شده، نیاز mandatory حل‌نشده صریح است و goal/policy تحویل partial را اجازه داده‌اند. در نبود امکان ادامه به علت اطلاعات/مجوز/قابلیت/بودجه، blocked و reason مشخص؛ خطای فنی غیرقابل جبران بدون نتیجهٔ قابل تحویل failed است. partial یا blocked الزاماً تشخیص علمی را نقض نمی‌کنند؛ پوشش جداگانه مرجع تفسیر است.

Retention اجرا/شواهد/نمونه‌های ارسالی باید در profile استقرار مشخص و به محدودیت داده میزبان متصل باشد. پاک‌سازی artifact موردارجاع run زنده مجاز نیست. نسخه اول auto-GC تا تعیین TTL استقرار خاموش است؛ محدودیت فضای دیسک پیش از پذیرش/اجرای گره کنترل می‌شود و کمبود فضا خطای روشن است. فرایند پاک‌سازی آینده باید وابستگی lineage و خروجی‌های pin‌شده را رعایت کند.

## ۱۱. مدل تصمیم‌گیری، مدل مولد و انتخاب ارائه‌دهنده

| نقش | ورودی | خروجی مجاز | کاربرد در این پروژه |
|---|---|---|---|
| DecisionProvider | شواهد محدود و گزینه/سؤال تعریف‌شده | Choice، احتمال گزاره یا Score با semantics معلوم | انتخاب اقدام، تشخیص mismatch معنایی یا نیاز به توضیح |
| PlanningProvider | goal، data context، capabilityهای مجاز و شواهد مشکل | QuerySpec یا PlanPatch ساختاریافته | ساخت ترکیب عملیات یا اصلاحی که template موجود ندارد |
| Renderer اختیاری | facts پذیرفته‌شده و coverage | نثر محدود به همین facts | توضیح خوانا؛ پیش‌فرض نسخه اول قالب قطعی است |

مستندات رسمی در ۲۰۲۶-۱۲-۱۵ بررسی شدند. این جدول ادعای بنچمارک یا پیشنهاد خرید نیست:

| ارائه‌دهنده نامزد | واقعیت مستند | جایگاه پیشنهادی | شرط استفاده |
|---|---|---|---|
| TypeSafe Jev 1.14 | شناسه `jev-1.14.0`؛ سؤال‌های Choice/Score/Noul و Box؛ تولید متن/کد آزاد ندارد | نامزد اول DecisionProvider؛ Box در دامنه اول استفاده نمی‌شود | مدل نسخه‌دار؛ evaluation روی فارسی و GIS |
| Google Gemini Decision 1 | API تخصصی تصمیم‌های بسته با خروجی عددی؛ با تولید متن/استدلال باز تفکیک شده است | adapter جایگزین DecisionProvider | availability حساب و semantics پاسخ تأیید شود |
| Microsoft-Decision-1.1 | مدل تصمیم در Foundry برای classification/routing/ranking/evaluation؛ rationale آزاد تولید نمی‌کند | adapter جایگزین DecisionProvider | deployment و ارزیابی همان task لازم است |
| مدل مولد با structured output | می‌تواند spec یا patch بسازد؛ معتبر بودن schema درستی روش را اثبات نمی‌کند | PlanningProvider اختیاری | provider/model مجاز استقرار و validator یکسان |

منابع: [TypeSafe Models](https://docs.typesafe.ai/models)، [TypeSafe architecture](https://docs.typesafe.ai/concepts/how-to-build-with-system-one)، [Google Decisions API](https://aistudio.google.com/docs/decisions-api)، [Microsoft Decision](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/how-to/use-foundry-models-microsoft-decision).

### سیاست استفاده و confidence

۱. hard checks پیش از قضاوت مدل انجام می‌شوند. اگر policy به‌تنهایی پاسخ را مشخص کند، مدل فراخوانی نمی‌شود.

۲. candidateهای Choice از قبل معتبر و مجازند؛ گزینهٔ abstain/insufficient_evidence و بررسی «آیا هیچ گزینه‌ای مناسب است؟» وجود دارد. مجموع احتمال روی گزینه‌های ناقص، شاهد کامل‌بودن فضای جواب نیست.

۳. سؤال‌های مستقل را می‌توان batch کرد. سؤال وابسته تنها پس از ترکیب قطعی پاسخ قبلی اجرا یا پاسخ غیرمرتبط آن نادیده گرفته می‌شود؛ مدل‌ها قرار نیست پاسخ یک سؤال را به‌عنوان hidden context سؤال همزمان دیگر داشته باشند.

۴. `probabilities` و `confidence` خام همراه تعریف provider ذخیره می‌شوند. confidence در TypeSafe خلاصه‌ای از توزیع است و احتمال top-choice تلقی نمی‌شود. [تعریف رسمی TypeSafe](https://docs.typesafe.ai/confidence). adapter نباید معنای ارائه‌دهندگان را با یک عدد بی‌نام یکسان کند.

۵. auto-act فقط با calibration profile معتبر برای ترکیب provider/model version، task، rubric/schema و زبان فعال می‌شود. بدون calibration، قضاوت مدل shadow/advisory است؛ مسیر نامطمئن به probe/clarification/blocked می‌رود. عدد 0.9 در این سند threshold عمومی نیست.

۶. refusal، timeout، schema نامعتبر یا نتیجه stale باعث اجرای ابزار نمی‌شود. failover فقط به provider ازپیش‌مجاز با calibration همان task و data policy مجاز است؛ semantic failure با تغییر پنهان provider حل‌شده تلقی نمی‌شود. داده به مقصد تازهٔ تأییدنشده فرستاده نمی‌شود.

۷. مدل مولد برای plan و critique می‌تواند یک مدل با دو نقش منطقی باشد، اما موافقت آن با خودش رأی مستقل محسوب نمی‌شود. acceptance اصلی به قواعد و evidence متکی است. هزینهٔ چندمدلی فقط وقتی پذیرفته می‌شود که آزمون پروژه آن را توجیه کند.

## ۱۲. قرارداد API، کتابخانه و سازگاری میزبان

### ۱۲.۱. سطح فعلی و rollout افزایشی

`POST /query` و `s3geo.query()` فعلی در مرحلهٔ اول با رفتار و شکل پاسخ خود باقی می‌مانند. API اجرای تطبیقی زیر **پیشنهادی و پیاده‌نشده** است. هر دو رابط جدید از یک AdaptiveRunService و همان Catalog/ExecutionPort استفاده می‌کنند؛ endpoint جدید موتور محاسباتی موازی ایجاد نمی‌کند.

| عملیات پیشنهادی | درخواست و پاسخ | semantics |
|---|---|---|
| `POST /analysis-runs` | query، named input refs، project ref و options محدود؛ 202 با run_id/state/revision و links | ثبت پایدار قبل از 202؛ idempotency key در scope معتبر؛ client نمی‌تواند policy/provider مجاز را افزایش دهد |
| `GET /analysis-runs/{id}` | run state، coverage، progress اندازه‌گیری‌شده، questions و refs نتیجه | پاسخ غیرنهایی به معنی success تحلیل نیست |
| `GET /analysis-runs/{id}/events?after=...` | eventهای مرتب با cursor و limit محدود | polling نسخه اول؛ cursor در scope همان run؛ SSE در دامنه اول نیست |
| `POST /analysis-runs/{id}/clarifications` | question_id، expected_revision و پاسخ ساختاریافته؛ 202 یا 409 | پاسخ stale/سؤال حل‌شده conflict؛ identity از host، نه body؛ تغییر GoalSpec ثبت می‌شود |
| `POST /analysis-runs/{id}/cancellation` | درخواست idempotent لغو؛ 202 با cancel_requested یا وضعیت terminal موجود | acknowledgment توقف plugin نیست |
| `GET /analysis-runs/{id}/result` | برای terminal، projection خروجی با coverage و artifacts؛ پیش از آن 409 | خروجی partial/failed پوشش مستقل دارد؛ نتیجهٔ قرنطینه‌شده public نمی‌شود |
| دریافت فایل | از manifest ثبت‌شده و مسیر فایل نسخه‌دار و مجاز | raw path پلاگین یا URL تولیدشده مدل route دانلود نمی‌شود |

پیشنهاد کتابخانه: entry point جدید `s3geo.analyze()` برای اجرای همان use case و بازگرداندن result شامل run_id و coverage؛ اجرای synchronous کتابخانه از همان controller استفاده می‌کند و state store می‌تواند temporary یا persistent انتخاب شود. resume نیاز به store پایدار صریح دارد. نام نهایی entry point انتخاب پیاده‌ساز است؛ توسعهٔ منطق GIS در wrapper ممنوع. نام `AdaptiveResult` فقط projection محصول است، جایگزین `GeoArtifact/GeoResponse` هسته نیست.

### ۱۲.۲. وضعیت و سازگاری پاسخ

| حالت داخلی terminal | projection پاسخ نهایی پیشنهادی | success |
|---|---|---|
| succeeded | status=success همراه coverage کامل الزامی | true |
| partially_succeeded | status=partial_success و unmet requirements | false، مطابق معنی فعلی assembler؛ خروجی معتبر ممکن است وجود داشته باشد |
| failed / blocked / cancelled | status=failed در envelope سازگار؛ run_state و reason دقیق جدا | false |
| queued تا finalizing و waiting_for_input | فقط run view غیرنهایی؛ response نهایی قدیمی جعل نمی‌شود | success نهایی ندارد |

شکل پاسخ عمومی قدیمی صرفاً با negotiate نسخه یا مهاجرت جدا تغییر خواهد کرد. در مسیر جدید، progress شامل تعداد steps پذیرفته/بررسی‌شده و revision است؛ درصد تخمینی در حضور replan درصد قطعی معرفی نمی‌شود. HTTP 202 یا 200 به معنی درست‌بودن تحلیل نیست.

الگوی document download باید مانند قرارداد موجود cookie/header-aware و از manifest باشد. adapter جدید می‌تواند نتیجه را پس از terminal در OutputService/RequestHistory projection فعلی ثبت کند و link به run بدهد؛ RunStore مرجع checkpoint و decision است، history فعلی فقط projection سابقه است. شکست انتشار خروجی در finalizing، success کاذب نمی‌سازد و با commit id قابل reconcile است.

### ۱۲.۳. مرز host

| مسئولیت | هسته این مخزن | میزبان S3Geo یا self-host operator |
|---|---|---|
| هویت و scope | RunAccessPort را مصرف و scope را با run ذخیره می‌کند | نشست معتبر، ACL و انتخاب context/worker |
| authorization | پیش از submit/read/resume/cancel و هر capability/probe بررسی | تعریف policy و مجوز منبع، provider و اثر جانبی |
| سهمیه | budget ledger محلی و رزرو مجوز معتبر | quota مرکزی و reservation معتبر در استقرار hosted |
| progress/clarification | endpoint و eventهای واقعی | gateway/transport allowlist و UI کاربر |
| isolation | namespace خصوصی و عدم اعتماد به metadata | process/UID/container، mount، egress و DB role |
| storage | RunStore و ArtifactStorePort | volume/backup و در آینده adapter object store |

actionهای پیشنهادی `analysis-runs.execute/read/respond/cancel` باید به policy hook و operation classification افزوده شوند. predicate فعلی `api/host_integration.py` این routeها را نمی‌شناسد؛ اجازهٔ workspace عمومی نباید ناخواسته معادل مجوز run جدید شود. در hosted profile، نبود mapping و trusted scope باعث unavailable شدن route جدید می‌شود؛ standalone فقط داخل context خصوصی و policy صریح اپراتور.

هیچ تغییر خارجی host در این تحویل مجاز یا انجام‌شده نیست. نمایش live قابلیت جدید منوط به پذیرش قرارداد میزبان، allowlist transport، CSRF برای mutation و آزمون ownership است. تفاوت backend-ready و host-integrated و released/live در گزارش مرحله بعد حفظ می‌شود.

MCP tools فعلی و QGIS chat loop در دامنه اول تغییر نمی‌کنند. exposure آیندهٔ ابزار adaptive run باید یک مالک orchestration داشته باشد؛ دو loop عامل روی یک run هم‌زمان تصمیم نمی‌گیرند. migration رستر/علمی نیز evaluator و روش ثابت خود را حفظ می‌کند، نه آنکه gate علمی با judgment عمومی جایگزین شود.

## ۱۳. جای‌گذاری در همین مخزن و مرز kernel

مسیرهای زیر پیشنهاد محل مسئولیت‌اند، نه فایل ساخته‌شده. نام و شکستن فایل‌های خرد به پیاده‌ساز واگذار می‌شود؛ جهت وابستگی و عدم رشد shim/facade الزام طراحی است.

| محل فعلی | مسئولیت پیشنهادی آینده | رفتار مهاجرت |
|---|---|---|
| `smart_spatial_system/domain/contracts/` | GoalSpec، evidence، assessment، decision، patch، policy و stateهای محصول | قرارداد pure؛ بدون FastAPI، SDK provider و filesystem |
| `smart_spatial_system/application/services/` | AdaptiveRunService/controller، context، evaluator و plan revision coordination | orchestration ماژولار؛ domain-specific GIS وارد controller نمی‌شود |
| `smart_spatial_system/application/` | portهای Execution، Decision، Planning، RunStore، Access و Artifacts | dependency injection؛ بدون client provider در قواعد domain |
| `smart_spatial_system/infrastructure/` | SQLite RunStore و provider adapters و private artifact storage | secrets در سرور؛ persistence و transport خارج از domain |
| `orchestrator/planning/` | استفاده از compiler/Catalog/validators و adapter runtime موجود | حذف همزمان و بازنویسی اجباری نیست؛ قراردادها استخراج تدریجی |
| `plugins/` و Catalog | محاسبات و probeهای عمومی دارای contract | API یا controller plugin را مستقیم import/fetch نمی‌کند |
| `api/routers/` و `api/host_integration.py` | run endpoints، schema و auth/action mapping | router نازک، delegation به use case |
| `orchestrator/service.py` و shimها | facade و re-export سازگار | منطق جدید در فایل بزرگ یا shim نوشته نمی‌شود |
| `s3geo/__init__.py` | wrapper entry point جدید | logic مشترک، بدون engine دوم |
| `orchestrator/kernel_artifacts.py` و response/output services | projection accepted artifact/coverage | مدل‌های اصلی kernel حفظ می‌شوند |
| `tests/` | unit، state-machine، contract و end-to-end محدود دامنه | آزمون واقعی قبل از تغییر رفتار در build آینده |

### تصمیم درباره اجرای مرحله‌ای

پیش از تغییر runtime، باید نسخهٔ نصب‌شدهٔ `geochat_kernel` از نظر step boundary، serialization artifact، resume، event hooks و cancellation بررسی شود. این بررسی فنی، مرحلهٔ discovery در plan آینده است، نه مجوز اجرای کد محصول اکنون.

اگر kernel مرز لازم دارد، ExecutionPort مستقیم adapter همان runtime می‌شود. اگر ندارد، adapter گذار، مرز invocation فعلی را با reuse resolver/kwargs/normalization موجود استخراج می‌کند؛ الگوریتم GIS، registry یا نوع artifact جدید نمی‌سازد. نیاز به upstream extension به‌صورت dependency مشخص ثبت می‌شود و تغییر ریپوی خارجی به‌خودی‌خود مجاز نیست.

هر run فقط یک runtime authority دارد. گزینهٔ فعلی double execution برای parity در adaptive production فعال نمی‌شود؛ قابلیت دارای اثر جانبی برای مقایسه دوبار اجرا نمی‌شود. آزمون parity روی fixture ایزوله یا capability pure انجام می‌شود. انتخاب adapter runtime پس از discovery در plan قفل و در RunRecord ثبت می‌شود؛ تصمیم دستی بی‌ثبت در حین اجرا وجود ندارد.

## ۱۴. سناریوهای مقایسه‌ای از آغاز تا پایان

| سناریو | رفتار محتمل/محدودیت فعلی | رفتار هدف | شواهد لازم برای پذیرش |
|---|---|---|---|
| فاصله پیاده؛ برنامه اولیه هندسی | function موفق می‌شود؛ ارزیابی معنایی عمومی پس از مرحله ندارد | mismatch ثبت؛ شبکه معتبر موجود باشد patch و invalidation فاصله/رتبه؛ در غیر این صورت توضیح/کمبود داده | method semantics، network scope و goal measurement |
| همه نقاط خارج آستانه ۱۰۰۰ متر | خروجی صفر ممکن است success باشد؛ تفسیر محدود | کنترل واحد، پوشش و predicate؛ صفرِ درست پذیرفته می‌شود؛ threshold ثابت | exact counts و distance evidence و requirement |
| CRS نامعلوم | context بعضی مسیرها ضعیف‌تر است و خطا دیرتر رخ می‌دهد | probe metadata؛ در نبود شاهد ASK_USER؛ هیچ نسبت‌دادن CRS از روی احتمال | provenance CRS و validation واقعی |
| امتیازها همگی صفر | field یا chaining اشتباه ممکن است بخشی از علت باشد؛ validatorهای مشخص موجود | بررسی factorها، missing fields و distribution؛ repair فقط با علت مستند؛ صفر واقعی پذیرفته | schema و checkهای traceable |
| خطر سیل در داده موجود نیست | در شرایطی enrich_risk با low تزریق می‌شود | unknown حفظ؛ امتیاز متکی به آن blocked/needs_input یا با assumption صریح و هدف بازنگری‌شده | منشأ risk و assumption status |
| provider خطای 401 می‌دهد | planning ممکن است به مسیر قدیمی نامرتبط بیفتد | provider unavailable؛ fallback فقط مجاز و calibrated یا blocked؛ هدف عوض نمی‌شود | failure class، policy و provider record |
| restart پس از فاصله، پیش از گزارش | اجرای گره‌ای checkpoint عمومی ندارد | فاصله accepted با snapshot معتبر reuse؛ ادامه فقط از گره آماده | committed manifest و fingerprint |
| cancel هنگام callable مسدودکننده | abort HTTP توقف محاسبه را ثابت نمی‌کند | cancel_requested واقعی؛ اجرای گره بعد متوقف؛ cancelled فقط پس از اثبات پایان invocation | event و invocation lifecycle |
| patch فقط ستون گزارش را تغییر می‌دهد | در loop عمومی repair پس از اجرا نیست | distance/score reuse؛ report/result projection دوباره ساخته می‌شود | dependency impact و acceptance گزارش |
| مدل با اطمینان بالا به schema ناقص رأی می‌دهد | schema و confidence در لایه‌ها متفاوت‌اند | hard validator رد می‌کند؛ رأی مدل اجازهٔ execution نمی‌سازد | failed check و policy denial |

نمونهٔ اجرای هدف: ثبت run → goal با walking و threshold=1000 → پروفایل دو لایه و شبکه → plan v1 → اجرای فاصلهٔ هندسیِ اشتباه و rejection → تصمیم PATCH_PLAN → plan v2 با مسیر شبکه → فاصله و فیلتر و رتبه با evidence → گزارش دارای coverage. تغییر threshold یا جایگزینی walking با هندسی بدون goal revision پذیرفته‌شده ممنوع است. در حالت معمول، PlanValidator باید mismatch شناخته‌شده را پیش از اجرا رد کند؛ نمونهٔ rejection پس از اجرا برای دفاع چندلایه و خطای contract/implementation است.

## ۱۵. کیفیت، ریسک و سنجش بهبود

### ۱۵.۱. خطاهای طراحی که باید مهار شوند

| ریسک | تصمیم مهار | محدودیت باقیمانده |
|---|---|---|
| planner معیار پذیرش را آسان کند | AcceptanceContract مستقل و goal immutable | طراحی نادرست خود rubric هنوز ممکن است |
| مدل خروجی خالی را شکست بداند | checks قطعی و EMPTY معتبر | ابهام سؤال ممکن است نیاز به کاربر داشته باشد |
| self-critique خطای مشترک بسازد | evidence و validator مرجع؛ رأی خود مدل تأیید مستقل نیست | داور معنایی خطاپذیر است |
| گزینه‌های محدود جواب صحیح نداشته باشند | scope check و abstain و planner اختیاری | تولید candidate کامل مسئلهٔ حل‌شدهٔ عمومی نیست |
| منبع خارجی prompt injection داشته باشد | دادهٔ منبع جدا و غیرقابل تبدیل به policy/tool instruction؛ schema و allowlist سرور | متن آلوده می‌تواند judgment را منحرف کند و باید آزموده شود |
| افشای context/secret | کمینه‌سازی state مدل، allowlist فیلد و مقصد، server-side config و redacted errors | قرارداد نگهداری provider باید در استقرار بررسی شود |
| تکرار اثر جانبی | external_write در دامنه اول ممنوع؛ staging و reconciliation | exactly-once عمومی وجود ندارد |
| drift داده یا نسخه | fingerprint و snapshot و versioned models/config | snapshot برخی منابع هزینه دارد؛ بدون آن reuse محدود است |
| حلقه بی‌پایان و هزینه | budget، repair/probe limits و no-progress hash | deadline orchestration تضمین kill همه plugins نیست |
| ناسازگاری host | route جدید opt-in و policy mapping صریح | تکمیل UI/gateway کار خارجی جداست |
| موتور دوم کنار kernel | ExecutionPort گذار و قراردادهای kernel مرجع | upstream feature gap نیاز به بررسی دارد |

این کنترل‌ها درباره اختیار واقعی controller و interfaces پیشنهادی‌اند؛ ادعای sandboxبودن process یا مصونیت کامل مدل مطرح نمی‌شود.

### ۱۵.۲. روش ارزیابی

سه بازو روی ورودی‌های snapshot یکسان مقایسه می‌شوند: مسیر فعلی، template/symbolic + decision-only و معماری ترکیبی. providerها روی همان taskها و rubric ثابت مقایسه می‌شوند. baseline دستی/مستقل برای نتیجهٔ GIS و label انسانی برای تصمیم/ابهام لازم است؛ ترجیح مدل به خودش ground truth نیست.

مجموعهٔ نخست پیشنهادی دست‌کم ۱۰۰ مسئلهٔ برچسب‌خورده در دامنه وکتوری، به فارسی و انگلیسی، شامل positive/negative/unknown و موارد ابهام، CRS، field chaining، empty result، provider failure و restart است. این تعداد حد طراحی برای شروع ارزیابی است، نه ادعای کفایت آماری برای خطای نادر. تغییر زبان، نسخه، rubric یا provider دادهٔ calibration جدا یا revalidation می‌خواهد.

| معیار | تعریف | بهبود مورد انتظار، بدون ادعای نتیجه فعلی |
|---|---|---|
| Goal satisfaction | الزامات mandatory با evidence درست انجام شده‌اند | فراتر از tool success |
| Semantic failure | روش اجرا با goal ناسازگار ولی موفق اعلام شده | باید کاهش یابد |
| Repair precision | patchهای اعمال‌شده که معتبر و حافظ هدف‌اند | اصلاح بی‌مورد کمتر |
| Repair recovery | موارد repairable که با همان هدف حل می‌شوند | جبران محدود و واقعی |
| Abstention quality | توقف/سؤال به‌جا و ادامهٔ ناموجه | کنترل unknown |
| Regression parity | خروجی و قرارداد baselineهای سالم | کاهش خرابی مهاجرت |
| Calibration | Brier/ECE یا معیار مناسب روی probabilities و task مشخص | threshold مبتنی بر داده |
| Budget و latency | هزینه کل run و تعداد calls/steps و p50/p95 | سنجش هزینهٔ هوشمندی |
| Resume integrity | reuse معتبر، عدم مصرف artifact ناقص و عدم اجرای مضاعف | اعتماد به بازیابی |
| Coverage reporting | تطابق گزارش با requirements و artifacts | ادعای بی‌شاهد کمتر |

شرط auto-act برای یک task: گزارش ارزیابی بر داده نماینده و holdout، threshold نسخه‌دار و موردقبول owner محصول؛ تا آن زمان advisory. هیچ نرخ موفقیت یا سرعتی صرفاً از نام Jev/Gemini/Microsoft به این پروژه نسبت داده نمی‌شود.

## ۱۶. مسیر مهاجرت و نقاط پذیرش پس از تأیید سند

این جدول ترتیب طراحی‌شدهٔ تحویل است؛ برنامه اجرایی فایل‌به‌فایل و کد بعد از تأیید کاربر تهیه می‌شود. هیچ مرحله‌ای اکنون شروع نشده است.

| مرحله آینده | خروجی قابل‌بررسی | شرط عبور | شرط بازگشت/محدودسازی |
|---|---|---|---|
| M0: baseline و kernel discovery | matrix قرارداد فعلی، محیط تست، ارزیابی step API kernel و fixtureها | assertionهای baseline واقعاً اجرا شوند؛ adapter انتخاب و مستند شود | collection error، Red نیست؛ بدون محیط درست build پیش نمی‌رود |
| M1: goal و data contracts | قراردادهای مشترک و golden fixtures بدون تغییر پیش‌فرض public | provenance/unknown و API/library context parity | رفتار قدیمی به‌صورت پیش‌فرض حفظ |
| M2: step execution و RunStore | مرحله‌بندی و commit/resume با provider fake | crash-window، fencing، orphan و cancellation tests | اجرای تطبیقی خاموش؛ store جدید اختیاری |
| M3: deterministic acceptance | evaluatorهای دامنه اول و coverage | mismatch، empty و unknown آزموده؛ هدف ثابت | قابلیت بدون contract خارج allowlist |
| M4: decision shadow | adapter Jev نسخه‌دار، recorded judgments و labeled comparison | عدم side effect تصمیم؛ failure/refusal و data policy صحیح | در نبود کالیبراسیون، auto-act ممنوع |
| M5: bounded adaptive loop | patchهای محدود و reuse/invalidation | adversarial patch، no-progress و budget tests | flag خاموش برای runهای تازه؛ run موجود pinned باقی می‌ماند |
| M6: API/کتابخانه و قرارداد host | endpoint/schema/transport قرارداد و آزمون integration | ACL/read/resume/cancel، backward compatibility و ownership | hosted route بدون integration unavailable |
| M7: pilot و گسترش | گزارش دستی مسائل واقعی و ارزیابی نسبت به baseline | تأیید owner و ثبت محدودیت‌ها | rollback تولید نتیجهٔ معتبر قبلی را حذف نمی‌کند |

گسترش رستر/علمی، MCP/QGIS، parallel scheduling، external write و PostgreSQL/queue adapter هرکدام تصمیم دامنه و پذیرش مستقل دارند. جایگزینی مسیر قدیمی `/query` پس از parity قرارداد، سازگاری frontend و تصمیم نسخه‌بندی انجام می‌شود؛ صرف آماده‌شدن controller مجوز حذف legacy نیست.

### معیارهای پذیرش الزام‌آور build آینده

| شناسه | معیار قابل‌آزمون |
|---|---|
| A01 | threshold، travel mode، mandatory requirement و hard check با patch مدل عوض نمی‌شوند؛ تغییر مجاز user goal revision دارد |
| A02 | API و کتابخانه برای همان ورودی و policy، GoalSpec/InputSnapshot هم‌معنی می‌سازند |
| A03 | هیچ downstream از attempt rejected/inconclusive، فایل ناقص یا revision stale مصرف نمی‌کند |
| A04 | پس از هر invocation، evidence/assessment ثبت می‌شود؛ بدون مدل هم technical/method checks انجام می‌شوند |
| A05 | مدل با confidence بالا نمی‌تواند hard failure یا forbidden capability را override کند |
| A06 | خروجی خالی درست، موفق است؛ داده مجهول و ریسک غایب به مقدار قطعی تبدیل نمی‌شوند |
| A07 | retry فقط روی class مجاز و snapshot معتبر؛ no-progress و budget loop را متوقف می‌کنند |
| A08 | patch گره گزارش نتایج مستقل را حفظ می‌کند؛ patch فاصله descendants را invalid می‌کند |
| A09 | crash قبل/بعد commit و stale lease نتیجهٔ مصرف‌شده یا invocation مضاعف نامجاز ایجاد نمی‌کند؛ unknown effects به reconciliation می‌روند |
| A10 | cancel_requested با cancelled تفکیک می‌شود؛ completion/cancel race و plugin مسدودکننده آزموده می‌شوند |
| A11 | idempotency در همان scope کار می‌کند؛ key یکسان با payload متفاوت conflict است؛ scope دیگر قابل بازیابی نیست |
| A12 | تمام read/resume/probe/cancel و artifactها policy و owner/scope معتبر دارند؛ metadata هویت نمی‌سازد |
| A13 | provider timeout/refusal/invalid/stale و فقدان calibration ابزار اجرا نمی‌کند؛ failover بدون اجازه داده ممنوع است |
| A14 | گزارش و دانلود فقط artifact ثبت‌شده و accepted را نشان می‌دهند؛ requirementهای انجام‌نشده حذف نمی‌شوند |
| A15 | baseline API، library، output، host و MCP موجود با تست مناسب پاس می‌شوند؛ محیط/تست اجرا‌نشده صریح گزارش می‌شود |
| A16 | هر run یک runtime authority دارد؛ double execution پل bridge در adaptive production ممنوع است |
| A17 | قبل از rollout auto-act، گزارش مقایسه با baseline، خطاهای مهم، هزینه/زمان و threshold task-specific بررسی می‌شود |
| A18 | هم‌زیستی legacy/adaptive در یک context سقف invocation تطبیقی را نقض و artifact آن را overwrite نمی‌کند؛ write به config مؤثر حین run طبق policy رد می‌شود و behavior پیش‌فرض context قدیمی حفظ است |

در تست‌های منفی و fault-injection، انتظار نقض صفر برای invariants قطعی A01/A03/A05/A09/A12 است؛ عبور مجموعه تست اثبات عدم خطا در تمام جهان واقعی نیست. KPIهای probabilistic پس از dataset واقعی و تحلیل هزینه خطا تعیین می‌شوند، نه با درصد ساختگی در این سند.

## ۱۷. تصمیم‌های باز و معنی تأیید کاربر

معماری و حدود بالا پیشنهاد مشخص این سندند. انتخاب نهایی provider production، آستانه‌های auto-act، profile هزینه/deadline/retention و هر قابلیت خارج دامنه اول باید پیش از rollout ثبت شوند؛ این‌ها مانع نوشتن plan یا fixtureها پس از تأیید نیستند، ولی برای فعال‌کردن production لازم‌اند. نام فایل‌های خرد، جزئیات indexing SQLite، polling interval و SDK نسخهٔ سازگار انتخاب پیاده‌ساز پس از discovery است؛ تعهد قرارداد را تغییر نمی‌دهد.

تأیید کاربر برای این سند یعنی پذیرش جهت معماری و دامنهٔ اولیهٔ وکتوری، حفظ engine موجود، کنترل قطعی بر تصمیم مدل، افزودن state/evidence/patch نسخه‌دار و rollout opt-in. پس از تأیید، spec/plan مرحله‌ای با TDD و quality gateهای پروژه تهیه می‌شود. تأیید سند به معنی مجوز deploy، تغییر ریپوی میزبان یا انتشار خارجی نیست. تا آن زمان فقط همین سند و یادداشت بازبینی تغییر می‌کنند.

## ۱۸. وضعیت بازبینی سند

بازبینی مستقل builder check در ۲۰۲۶-۱۲-۱۵ انجام شد؛ وظیفهٔ بازبین، یافتن پرسش‌هایی بود که پاسخشان پیش از نوشتن plan لازم است، نه پیاده‌سازی یا تأیید runtime.

| نوبت | یافته | اقدام در سند | نتیجه |
|---|---|---|---|
| اول | سقف یک invocation در context می‌توانست سراسری یا فقط adaptive تفسیر شود؛ هم‌زیستی legacy دامنهٔ تغییر را مبهم می‌کرد | بخش ۹ سقف را adaptive-only کرد؛ snapshot و namespace و config policy هم‌زیستی، محدودیت ظرفیت legacy و A18 افزوده شدند | رفع در نسخه 0.2 |
| دوم | سازگاری رفع ابهام با reuse، بازیابی و ownership بررسی شد | بازبین متن اصلاح‌شده را خواند | «ابهام مهمی برای برنامه‌ریزی باقی نمانده است.» |

کنترل مستندات: پیوندهای محلی resolve شدند و ستون‌های جدول‌ها بررسی شدند. تنها فایل تازه این سند است؛ فایل‌های محصول، `.planning/`، تنظیمات و runtime تغییر نکرده‌اند. هیچ تست runtime تازه یا تماس با API مدل برای ارزیابی کیفیت انجام نشده است. منبع مشخصات providerها، مستندات عمومی رسمی است. آمادگی سند برای برنامه‌ریزی جای تأیید کاربر، آزمون امنیتی اجرا، baseline تست یا معیار rollout را نمی‌گیرد.
