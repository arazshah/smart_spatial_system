# اجرای تطبیقی در نسخهٔ 0.9.0

این قابلیت در نسخهٔ 0.9.0 به‌صورت opt-in عرضه می‌شود. نصب نسخه، استقرار یا فعال‌سازی خودکار روی میزبان نیست. طراحی تأییدشده در `docs/superpowers/specs/2026-12-15-adaptive-spatial-orchestration-design.fa.md` است.

## تفاوت با مسیر قبلی

| موضوع | مسیر موجود query | مسیر جدید analyze / analysis-runs | دلیل بهبود |
|---|---|---|---|
| کنترل | ساخت و اجرای پلن در درخواست | کنترل‌گر پایدار با وضعیت و revision | امکان ادامه، توقف و مشاهدهٔ پیشرفت |
| هدف | QuerySpec و خروجی برنامه | GoalSpec ثابت، الزام‌ها و coverage مستقل | اجرای بدون خطا لزوماً پاسخ کامل محسوب نمی‌شود |
| ارزیابی | نتیجهٔ executor | ارزیابی ورودی، پیش‌شرط روش و خروجی هر مرحله | خروجی ردشده وارد downstream نمی‌شود |
| اصلاح | اجرای مجدد درخواست | patch محدود با base revision و invalidation | حفظ خروجی مستقل و جلوگیری از تغییر پنهانی مسئله |
| داده | ورودی مستقیم/مراجع موجود | snapshot، hash، profile و provenance | جلوگیری از مصرف دادهٔ تغییرکرده |
| بازیابی | مسیر legacy موجود | SQLite، checkpoint، event و fencing | ادامه پس از restart بدون replay خروجی commit‌شده |
| مدل | برنامه‌ریز موجود | PlanningProvider و DecisionProvider جدا | تعویض مدل بدون واگذاری اختیار اجرا |
| شکست | پاسخ خطا | retry محدود، probe تشخیصی، clarification یا blocked | واکنش متناسب با نوع شکست |
| خروجی | envelope موجود | همان projection هسته به همراه coverage و artifact پذیرفته‌شده | گزارش صریح نتیجهٔ ناقص و دانلود قابل ردیابی |
| امنیت | auth/policy موجود | همان auth به‌اضافهٔ scope اجباری و فضای خصوصی run | metadata مرورگر هویت تعیین نمی‌کند |

## چرخهٔ اجرا

۱. میزبان context خصوصی و policy و providerها را تعیین می‌کند؛ سرویس ورودی و هدف را snapshot می‌گیرد و درخواست را idempotent ثبت می‌کند.
۲. ورودی‌های نام‌دار resolve و با helperهای موجود profile می‌شوند. مسیر ساده فقط یک فیلتر عددی صریح یا nearest دو لایه را می‌فهمد. درخواست مبهم یا ترکیبی clarification می‌گیرد یا به برنامه‌ریز تزریق‌شده می‌رود؛ parser ادعای فهم عمومی زبان ندارد.
۳. QuerySpec با همان DeterministicPlanner و Catalog/Registry به DAG تبدیل می‌شود. قابلیت ممنوع، پیش‌شرط نامعلوم و هدف پوشش‌داده‌نشده مانع موفقیت می‌شوند.
۴. هر tick فقط مرحلهٔ آماده را با DagExecutor موجود اجرا می‌کند. snapshot، مشاهده و assessment ثبت می‌شوند؛ تنها خروجی accepted قابل مصرف است.
۵. خطای transient ساختاریافته ممکن است با backoff محدود retry شود. probe فقط تشخیصی و read-only است. پیشنهاد مدل با schema، revision، بودجه، hard checks و حفظ semantics/lineage کنترل می‌شود؛ تغییر threshold یا dataset موضوع مجاز نیست.
۶. patch، خروجی‌های وابسته را invalidate می‌کند؛ خروجی مستقل حفظ می‌شود. تغییر کاربر از طریق clarification، goal revision جدا دارد و درخواست اصلی حفظ می‌شود.
۷. coverage نتیجه را succeeded، partially_succeeded، failed یا blocked می‌کند. حالت waiting_for_input نهایی نیست؛ لغو ابتدا cancel_requested است و در مرز امن اعمال می‌شود.

## استفاده از کتابخانه

```python
from orchestrator.service import OrchestratorService
from smart_spatial_system.adaptive.bootstrap import create_adaptive_service
from s3geo import analyze

orchestrator = OrchestratorService()  # در میزبان، تنظیمات خصوصی موجود را بدهید
adaptive = create_adaptive_service(orchestrator, context_id="trusted-private-context")
outcome = analyze(adaptive, "sites value > 10", {"sites": geojson_feature_collection})
run = outcome["run"]
result = outcome["result"]  # اگر منتظر پاسخ کاربر باشد None است
```

factory از runtime خصوصی و enabled registry سرویس موجود استفاده می‌کند. `{"upload_ref": "opaque-upload-id"}` از upload resolver موجود خوانده می‌شود. `source_ref` فقط با `input_resolver(name, reference)` مجاز میزبان فعال است؛ کنترل ACL و شبکه مسئولیت میزبان است. این resolver نباید URL یا مسیر دلخواه کاربر را بدون بررسی باز کند.

`analyze` همان کنترل‌گر را تا پایان، انتظار ورودی، عدم پیشرفت یا max_steps دنبال می‌کند؛ سقف driver لغو مصنوعی ایجاد نمی‌کند. سرویس را در طول عمر context نگه دارید؛ ساخت سرویس به‌ازای هر درخواست الگوی مناسب hosted نیست.

## اتصال API

`create_app(service=orchestrator, adaptive_service=adaptive, adaptive_access_dependency=trusted_dependency)` مسیرها را فعال می‌کند. بدون dependency صریح، ساخت app خطا دارد؛ بدون adaptive_service مسیرهای جدید وجود ندارند. dependency میزبان باید احراز هویت/مجوز واقعی را بررسی و `request.state.adaptive_context_id` را برابر context سمت سرور تنظیم کند؛ مقدار header/body به‌تنهایی معتبر نیست. app به یک context خصوصی متصل است؛ برای چند tenant نیاز به مسیریابی و isolation واقعی میزبان است.

| روش | مسیر | رفتار |
|---|---|---|
| POST | `/analysis-runs` | query، inputs، goal اختیاری؛ 202 و run؛ header اختیاری Idempotency-Key |
| GET | `/analysis-runs/{run_id}` | وضعیت و revision |
| GET | `/analysis-runs/{run_id}/events?after=0&limit=100` | وقایع صفحه‌بندی‌شده |
| GET | `/analysis-runs/{run_id}/result` | نتیجهٔ terminal؛ پیش از آن 409 |
| GET | `/analysis-runs/{run_id}/artifacts/{artifact_id}` | فقط خروجی accepted با hash معتبر و scope درست |
| POST | `/analysis-runs/{run_id}/clarifications` | question_id، expected_revision، answer؛ پاسخ 202 |
| POST | `/analysis-runs/{run_id}/cancellation` | درخواست لغو؛ پاسخ 202 |

answer برای رفع ابهام می‌تواند `{"text":"sites value > 10"}` باشد؛ پاسخ باید با question و revision فعلی سازگار باشد. API عمومی endpoint آزاد patch ندارد؛ patch برنامه‌ای از service و قواعد کنترل‌شده می‌گذرد. lifespan، dispatcher را شروع و متوقف می‌کند؛ startup به queue ذخیره‌شده رجوع می‌کند.

خروجی شامل status/success، run_state، coverage، outputs، node_outputs، artifacts، layers، steps/trace و warnings است. partial_success، success=true نیست. لینک دانلود نسبی است و gateway میزبان باید auth و base path را حفظ کند.

## مدل‌ها و حدود اختیار

مسیر rule-based کلید مدل نیاز ندارد. `LLMPlanningProvider` با client موجود تزریق می‌شود؛ اتصال به Gemini/Microsoft/سایر ارائه‌دهندگان نیازمند adapter سازگار client میزبان است و این نسخه SDK اختصاصی همهٔ آن‌ها را اضافه نمی‌کند. `JevDecisionProvider` و `JevHTTPTransport` اتصال صریح، timeout محدود و مدل pinned `jev-1.14.0` دارند؛ هیچ کلید پیش‌فرضی وجود ندارد.

confidence معادل احتمال صحت مکانی نیست. بدون CalibrationProfile معتبرِ هم‌دامنهٔ task/model/schema/locale، تصمیم advisory است. fixture مصنوعی گزارش calibration واقعی نیست. provider فقط context محدود و پاک‌سازی‌شده می‌بیند؛ هندسه/نمونه‌های خام و secrets ارسال نمی‌شوند. hard failure با confidence بالا قابل دورزدن نیست. failover خودکار بین ارائه‌دهندگان داده فعال نشده است.

## سیاست و نگهداری

پیش‌فرض RunPolicy: یک invocation تطبیقی همزمان در context، ۲۰ invocation، ۳ patch، ۳ probe، ۲ retry، ۱۰ model call، deadline ۳۰۰ ثانیه از ثبت درخواست و سقف artifact برابر ۲۵۶ MiB. سقف ورودی provider ۶۵۵۳۶ بایت است؛ پاسخ و prompt برنامه‌ریز نیز محدودند. policy فقط سمت سرور تنظیم می‌شود. بودجهٔ پولی بدون estimator قابل اتکا fail-closed است.

تغییر API مربوط به plugin/config هنگام run غیرنهایی 409 می‌گیرد؛ drift فایل و env referenceها هم hash را عوض و run را متوقف می‌کند. legacy خارج از سقف invocation تطبیقی است؛ ظرفیت کل باید در میزبان مدیریت شود.

artifactها content-addressed، context-bound و hash-verified هستند. `cleanup_orphans` فقط با مجموعهٔ کامل manifestهای زنده، retention و جلوگیری میزبان از نوشتن همزمان فراخوانی شود؛ GC خودکار یا حذف run عمومی وجود ندارد. SQLite نیازمند backup/retention متناسب با میزبان است.

claim ناشناخته یا attempt قطع‌شده خودکار replay نمی‌شود؛ reconciliation لازم است. recover_claim فقط پس از اثبات پایان worker قدیمی مجاز است. deadline و cancellation، plugin CPU-bound را فوراً kill نمی‌کنند؛ توقف در مرز اجراست. worker خصوصی sandbox امنیتی کامل نیست.

دامنهٔ این انتشار vector و عملیات pure allowlist است؛ raster adaptive، SQL/write دلخواه، browsing آزاد، یادگیری آنلاین و UI جدید جزء آن نیستند. خروجی PDF جدید تضمین نشده است. معیارهای علمی پیچیدهٔ نامدل‌شده unknown می‌مانند. rollout خودکار مدل نیازمند ارزیابی واقعی هزینه/زمان/خطا در پروژهٔ میزبان است.
