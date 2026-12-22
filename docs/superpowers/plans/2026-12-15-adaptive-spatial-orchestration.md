# برنامه اجرای هدایت تطبیقی تحلیل مکانی

تأیید طراحی و دستور شروع پیاده‌سازی: کاربر، ۲۰۲۶-۱۲-۱۵.

**Goal:** اجرای opt-in وکتوری با goal ثابت، ارزیابی مراحل، patch محدود، ذخیره پایدار و قرارداد API قابل‌کنترل.

**Architecture:** کنترل محصول بالای Catalog/DAG/Registry موجود؛ هیچ موتور GIS موازی ساخته نمی‌شود. Decision و Planning port جدا و provider واقعی تا ارزیابی advisory است. SQLite خصوصی metadata را نگه می‌دارد.

**Tech Stack:** Python 3.11+، FastAPI، dataclasses/Pydantic موجود، SQLite استاندارد، pytest.

**Spec:** [طراحی تأییدشده](../specs/2026-12-15-adaptive-spatial-orchestration-design.fa.md).

## قیود مشترک

هدف، mandatory و threshold با patch عوض نشوند؛ unknown حفظ شود؛ external_write ممنوع؛ یک invocation adaptive در context؛ رفتار legacy پیش‌فرض حفظ؛ auth از metadata ساخته نشود؛ اثر نامعلوم replay نشود؛ مدل بدون calibration مجوز execution ندهد. commit و انتشار در این اجرای اولیه انجام نمی‌شود.

## تمرکز بازبینی

ورودی mutable و restart؛ patch با base کهنه؛ شکست validator با confidence بالا؛ race لغو/completion؛ ownership در read/resume/download. هر مالک تست‌های منفی مربوط به مسئولیتش را اضافه می‌کند.

## M0 — محیط و قرارداد هسته

- [x] نصب وابستگی‌ها در venv موقت و مستقل از checkout؛ ثبت نسخه و بررسی step boundary هسته.
- [x] اجرای baseline planner، executor، API shape و host؛ collection error به عنوان Red پذیرفته نیست.

## M1/M2 — قرارداد و persistence

مالک فایل‌ها: `smart_spatial_system/adaptive/contracts.py`، `store.py` و `tests/test_adaptive_contracts.py` و `test_adaptive_store.py`.

رابط‌ها: immutable GoalSpec/Requirement، RunPolicy، Assessment، EvidencePacket، DecisionRecord، PlanPatch؛ SQLiteRunStore با create/get/list_events/transition و optimistic revision، idempotency context-local و ذخیره goal/plan/attempt/artifact metadata. ذخیره بدون واردکردن orchestrator در domain.

- [x] ابتدا تست goal immutable، conflict، idempotency و stale transition نوشته و شکست assertion مشاهده شود.
- [x] حداقل implementation و سپس تست restart، transactional event، namespace و corrupt storage.
- [x] تست‌ها در محیط مجزا پاس شوند و محدودیت هر interface ثبت شود.

## M3/M5 — اجرا و پذیرش

مالک فایل‌ها: `smart_spatial_system/adaptive/controller.py`، `execution.py`، `evaluation.py` و `tests/test_adaptive_execution.py`.

مصرف: قرارداد و store مرحله قبل. تولید: AdaptiveRunService.submit/get/process_next/clarify/cancel/result؛ context معتبر constructor است. executor یک capability را از registry موجود فراخوانی می‌کند؛ compile همان DeterministicPlanner است. capability allowlist برای دامنه اول، snapshot ورودی، evidence و check مستقل و patch نسخه‌دار لازم است.

- [x] Red برای nearest/filter fixture واقعی، reject downstream، empty معتبر و unknown CRS.
- [x] Green با pipeline موجود و ذخیره artifacts؛ بدون external_write یا shell.
- [x] Red/Green برای patch و invalidation، retry محدود، no-progress، cancel و interrupted attempt.
- [x] مدل fake برای خطای عمدی روش؛ confidence hard failure را override نکند.

## M4 — portهای تصمیم و برنامه‌ریزی

مالک فایل‌ها: `smart_spatial_system/adaptive/providers.py` و `tests/test_adaptive_providers.py`.

رابط‌ها: DecisionProvider.evaluate(request) و PlanningProvider.propose(goal,context,evidence)، پاسخ typed و provider/model version. adapter Jev نسخه‌دار و explicit transport/config؛ هیچ کلید پیش‌فرض یا تماس شبکه در unit test. semantics confidence حفظ شود؛ unknown/refusal/stale محافظه‌کارانه.

- [x] تست fake transport و malformed/refusal/timeouts پیش از implementation.
- [x] پاسخ probabilities اعتبارسنجی و advisory بدون calibration.
- [x] contract tests بدون هزینه واقعی مدل پاس شوند.

## M6 — API و کتابخانه

مالک فایل‌ها: `api/routers/analysis_runs.py`، wiring کوچک `api/main.py` و action mapping `api/host_integration.py`؛ entry point نازک کتابخانه پس از service تثبیت‌شده.

رابط HTTP مطابق بخش۱۲ طراحی: submit202، detail، events cursor، clarification expected_revision، cancellation و result409 قبل terminal. routeها opt-in با dependency معتبر scope و policy؛ نبود trusted context در hosted موجب unavailable.

- [x] Red برای disabled default، authentication و scope traversal، idempotency، stale clarify، pending result و cancel.
- [x] Green با سرویس مشترک و policy هر mutation؛ legacy query unchanged.
- [x] smoke end-to-end با پلاگین واقعی و checkpoint؛ schema و محدودیت‌ها مستند شوند.

## M7 — یکپارچه‌سازی و تحویل

- [x] آزمون‌های A01–A18 به فایل‌های تست نگاشت و gapها صریح ثبت شوند.
- [x] baseline، تست‌های جدید و lint مناسب اجرا شوند.
- [x] بازبینی مستقل correctness و security پیش از هر commit؛ یافته‌ها اصلاح شوند.
- [x] گزارش واقعی از قابلیت‌های اجراشده و بخش‌های pilot/calibration/host که هنوز آماده نیستند؛ rollout مدل و انتشار خودکار انجام نشود.

اجرای کار با مالکیت فایل جدا و reviewer انجام می‌شود؛ همه در همان workspace هستند و تغییرات یکدیگر را برنمی‌گردانند. این plan اجازه تغییر repo خارجی یا live نمی‌دهد.


## نتیجهٔ اجرای محلی

تکمیل و verification: 2793 passed، 7 skipped؛ lint محدوده و installed-wheel smoke موفق. نگاشت A01–A18 و محدودیت rollout در `docs/handoffs/adaptive-0.9.0-verification.fa.md` است. A17 شرط ارزیابی واقعی پیش از auto-act است و انجام benchmark زنده یا calibration در این اجرای محلی ادعا نشده. انتشار، استقرار و اتصال UI میزبان انجام نشده‌اند؛ scope محلی مصوب تحویل شده است.
