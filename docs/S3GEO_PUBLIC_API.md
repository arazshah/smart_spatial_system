# API عمومی کتابخانهٔ S3Geo

`import s3geo` facade عمومی بسته است. مسیرهای `query()`, `registry()` و `analyze()` برای کد موجود حفظ شده‌اند.

## ورود سریع

```python
import s3geo

result = s3geo.query(
    "Find clinics within 500 meters of each neighborhood",
    layers={"neighborhoods": neighborhoods, "clinics": clinics},
)
```

## Namespaceهای عمومی

```python
import s3geo
from s3geo.planning import QuerySpec
from s3geo.adaptive import DecisionRequest

# تمام exportهای پایدار orchestration و planning
service_type = s3geo.orchestrator.OrchestratorService
query_type = QuerySpec

# API تطبیقی و storage
request_type = DecisionRequest
run_store_type = s3geo.storage.SQLiteRunStore
artifact_store_type = s3geo.storage.ObjectArtifactStore

# Pluginها پویا هستند و از registry resolve می‌شوند
registry = s3geo.registry()
buffer = registry.resolve("buffer_vector_features").callable
```

## قرارداد exportها

- `s3geo.__all__` فهرست رسمی `from s3geo import *` است و فقط نمادهای عمومی را دارد.
- exportهای ریشه شامل نام‌های عمومی `orchestrator.__all__`، `orchestrator.planning.__all__`، `s3geo.adaptive.__all__` و `s3geo.storage.__all__`، به‌علاوهٔ API تاریخی S3Geo هستند.
- re-exportها همان class/function منبع‌اند؛ facade نسخهٔ دوم از آن‌ها نمی‌سازد.
- Pluginها با `registry()` و `resolve()` در دسترس‌اند؛ همهٔ توابع plugin به نام flat در ریشه منتشر نمی‌شوند چون registry و وابستگی‌های اختیاری آن پویا هستند.
- helperهای داخلی و نام‌های دارای پیشوند `_` جزو API عمومی نیستند.
- import کردن `s3geo` هیچ درخواست شبکه‌ای نمی‌فرستد و API key را نمی‌خواند. ساخت client یا فراخوانی provider فقط با درخواست صریح برنامه انجام می‌شود.

## API تطبیقی

`s3geo.adaptive` همهٔ گروه‌های عمومی و پایدار adaptive را صادر می‌کند: قرارداد و acceptance، evidence و uncertainty، semantic/data binding، validation، network/raster adapters، worker/runtime، persistence/cache/replay، budget/calibration، اثرهای کنترل‌شده، scheduler/telemetry و release verification. exportها lazy هستند تا `import s3geo` ماژول provider/worker را بی‌دلیل بار نکند. در این نسخه فهرست adaptive برابر ۱۴۳ نام و کل `s3geo.__all__` برابر ۲۵۶ نام است؛ آزمون‌ها وجود، resolve و wildcard export هر نام را بررسی می‌کنند.

نمونه‌های اضافی:

```python
from s3geo.adaptive import (
    AcceptanceContract,
    DatasetRegistry,
    WorkerSupervisor,
    validate_ranking,
    replay_computational,
)
```

API مستقیم سطح پایین همچنان از namespaceهای `smart_spatial_system.adaptive.*` برای توسعهٔ داخلی در دسترس است و قرارداد ثبات آن با facade عمومی یکی نیست.

## ماتریس قابلیت‌ها و مسیر دسترسی

شمارش snapshot فعلی با `.venv/bin/python` در checkout انجام شد: root facade دارای **۲۵۶ نام export یکتا**، `s3geo.adaptive` دارای ۱۴۳، `s3geo.storage` دارای ۶، `s3geo.planning` دارای ۲۱ و `orchestrator` دارای ۶۵ نام است. این تعدادها هم‌پوشانی دارند و جمع آن‌ها تعداد قابلیت‌ها نیست. ماتریس زیر قابلیت‌ها را به **۱۴ گروه Adaptive، پنج گروه planning/orchestration و قابلیت‌های registry/query** تقسیم می‌کند؛ شمارش دقیق APIهای export با شمار رفتارهای مستقل یکی نیست.

| قابلیت پایدار | Import عمومی | فراخوانی / ورودی | خروجی و خطاهای محتمل |
|---|---|---|---|
| اجرای پرسش انتها‌به‌انتها | `import s3geo` | `s3geo.query(text, layers=...)` | `S3GeoResult`; `LLMSpecGenerationError`, `PlanningError`, `S3GeoExecutionError` |
| اجرای کنترل‌شده با سرویس | `from s3geo import AnalysisApplication` | ساخت application با store/registry و سپس `analyze(...)` | نتیجهٔ تحلیل؛ خطای قرارداد یا مجوز به شکل خطا/وضعیت مسدود ثبت می‌شود |
| فهرست و resolve پلاگین | `from s3geo import registry` | `registry().resolve(capability_name)` | capability descriptor؛ نام ناشناخته با خطای resolve registry |
| برنامه‌ریزی | `from s3geo.planning import QuerySpec, DeterministicPlanner` | ساخت spec معتبر و `build(spec)` | DAG/plan؛ `PlanningError` برای طرح نامعتبر |
| اجرای DAG | `from s3geo import DagExecutor, RegistryCapabilityResolver` | `execute(plan, initial_inputs=...)` | خروجی DAG؛ `DagExecutionError` و `CapabilityResolutionError` |
| ارزیابی، پذیرش و شواهد | `from s3geo.adaptive import evaluate_inputs, assess_coverage, build_evidence` | ورودی operation، قرارداد و assessmentها | ساختار ارزیابی/شواهد؛ `ValueError` برای قرارداد ناسازگار |
| validatorهای GIS | `from s3geo.adaptive import validate_filter, validate_distance, validate_ranking` | دیکشنری ورودی شامل source/target/output و پارامترها | assessment دارای outcome/issues/metrics؛ ورودی ناقص نتیجهٔ نامعلوم یا رد می‌دهد |
| شبکه و رستر علمی | `from s3geo.adaptive import validate_network_inputs, validate_raster_inputs` | node، kwargs و goal مطابق adapter | assessment؛ جزئیات عدم پشتیبانی در reason code |
| ذخیرهٔ run و artifact | `from s3geo.storage import SQLiteRunStore, ObjectArtifactStore` | مسیر SQLite یا تنظیمات backend artifact | store؛ خطای I/O/اتصال یا قرارداد هنگام عملیات |
| کارگر، صف و پایش | `from s3geo.adaptive import WorkerSupervisor, FairScheduler, RuntimeTelemetry` | پیکربندی supervisor/scheduler و portها | lifecycle/metric؛ خطای پیکربندی یا شکست port |
| replay و reproducibility | `from s3geo.adaptive import replay_computational, build_reproducibility_manifest` | run/artifact و نسخهٔ اجرایی ثبت‌شده | نتیجه و manifest؛ عدم تطبیق نسخه به‌صورت خطای replay |

### شمار گروه‌ها و وضعیت آزمون رفتاری فعلی

آخرین آزمون از Wheel v9 نصب‌شده در an independent temporary venv outside the checkout و از working directory برابر `/tmp` اجرا شد. مسیر import ثبت‌شده زیر همان venv و بیرون checkout بود. اسکریپت تکرارپذیر `scripts/verify_s3geo_wheel.py`، ۲۳ گروه رفتاری را اجرا کرد:

| گروه رفتاری | رفتار واقعی تأییدشده | وضعیت |
|---|---|---|
| planning و orchestration/DAG | ساخت QuerySpec، برنامه‌ریزی و اجرای plugin buffer از DAG | پاس |
| dynamic registry و بردار | resolve و اجرای buffer با خروجی هندسی | پاس |
| filter، distance، ranking | validatorهای مرجع روی خروجی با assertion نتیجه | پاس |
| network | shortest path واقعی به‌علاوه validator شبکه | پاس |
| raster/scientific | پذیرش خروجی شاخص با provenance، CRS و شمار pixel معتبر | پاس؛ plugin محاسبهٔ raster آزمایش نشد |
| acceptance/coverage | ارزیابی قرارداد coverage | پاس |
| provenance و replay | ساخت manifest و replay سازگار | پاس |
| dataset registry/context | register و خواندن featureها | پاس |
| semantic binding | اتصال مفهوم به فیلد با profile و alias | پاس |
| evidence/projection | تجمیع assessment و metrics | پاس |
| SQLite run storage | create/get run | پاس |
| scoped cache | put/get تحت scope، revision و data hash | پاس |
| budget ledger | رزرو بودجهٔ محلی | پاس |
| object artifact | put/get با client پروتکلی حافظه‌ای و checksum | پاس؛ سرویس S3 واقعی آزمایش نشد |
| worker lifecycle | اجرای process worker و خواندن نتیجه | پاس |
| durable scheduler | enqueue واقعی | پاس |
| telemetry | پذیرش event allowlist شده | پاس |
| release/handoff | اعتبارسنجی manifest با staging در وضعیت pending | پاس |
| AnalysisApplication | submit، اجرای worker، دریافت نتیجه با principal/scope مجازشده | پاس |

`s3geo.query()` نیز از facade تا اجرای plugin با `StaticLLMClient` scripted به‌صورت رفتاری اجرا شد؛ این شاهد صحت wrapper و DAG است و benchmark مدل زنده نیست.

یک گروه رفتاری اضافه نیز نبود dependencyهای اختیاری را بررسی کرد: نبود rasterio، H3، psycopg و WeasyPrint خطای روشن/شکست کنترل‌شده می‌دهد؛ محیط Wheel همچنین بدون MCP بالا آمد و facade import شد.

نصب مثبت extraها نیز روی همان Wheel در an independent temporary venv with optional extras, outside the checkout اجرا شد: H3 یک cell ساخت، rasterio GeoTIFF واقعی ۲×۲ را خواند، WeasyPrint PDF واقعی ساخت، psycopg بار شد و خطای اتصال به پورت loopback بدون DB را برگرداند، و MCP server روی stdio بالا آمد و ۸۲ ابزار را معرفی کرد. همچنین با تنظیمات موجود در `.env` یک canary واقعی ParsPack اجرا شد: `ObjectArtifactStore.put`, `get`, مقایسهٔ SHA-256 و حذف شیء همگی پاس شدند؛ canary پاک‌سازی شد و credential/key ذخیره نشده است.

**شکاف‌های باقی‌مانده:** اتصال موفق به PostGIS واقعی آزمایش نشده است. بنابراین ۲۳ گروه فوق، smoke مثبت extraها و canary واقعی S3 پاس‌اند ولی پوشش کامل همهٔ قابلیت‌های عمومی ادعا نمی‌شود.

APIهای runtime و storage به شکل lazy در namespace بار می‌شوند. Namespaceهای `s3geo.orchestrator`, `s3geo.planning`, `s3geo.adaptive` و `s3geo.storage` مسیرهای اصلی‌اند؛ registry مسیر دسترسی به قابلیت‌های dynamic plugin است. از مسیرهای داخلی `smart_spatial_system.*` برای مصرف عمومی استفاده نکنید.

نمونهٔ اجرای validator:

```python
from s3geo.adaptive import validate_ranking

assessment = validate_ranking({
    "source": {"features": source_features},
    "output": {"features": ranked_features},
    "score_field": "score",
    "descending": True,
})
if assessment.outcome != "passed":
    raise ValueError(f"ranking validation failed: {assessment.issues}")
```

پوشش عملکردی و بسته‌بندی با `tests/test_s3geo_public_api.py` و نصب wheel در محیط مستقل gate می‌شود؛ صرف resolve شدن نام‌ها برای قبولی کافی نیست. وابستگی‌های اختیاری `postgis`, `raster`, `pdf`, `mcp` و `h3` با extraهای متناظر در `pyproject.toml` نصب می‌شوند؛ نبود آن‌ها قابلیت وابسته را در registry در دسترس نمی‌گذارد و به‌عنوان قابلیت موفق وانمود نمی‌شود.

## سازگاری

`s3geo.query` مسیر legacy زبانی است و رفتار آن تغییر نکرده است. `s3geo.analyze` یک service تطبیقی می‌گیرد و از همان application runtime استفاده می‌کند. `s3geo.AnalysisApplication` برای میزبان‌هایی است که scope و authorization را خودشان configure می‌کنند.
