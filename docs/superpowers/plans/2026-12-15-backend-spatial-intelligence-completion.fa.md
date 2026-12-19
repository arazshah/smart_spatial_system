# برنامهٔ جامع تکمیل هوشمندی مکانی بک‌اند

> برای مجریان: پس از تأیید کاربر، مهارت `superpowers:executing-plans` یا روش subagent-driven مجاز برای اجرای task-by-task استفاده شود. checkboxها صرفاً با شواهد واقعی تکمیل می‌شوند.

**هدف:** تبدیل متن و دادهٔ کاربر به تحلیل مکانی قابل ارزیابی، قابل اصلاح و قابل توضیح، از فهم مسئله تا پاسخ مستند و اجرای پایدار.

**معماری:** تکمیل تدریجی لایهٔ کنترل بالای QuerySpec/Catalog/Registry/DagExecutor موجود؛ قرارداد مسئله و معیار پذیرش مستقل از پیشنهاد مدل؛ توسعهٔ دامنه فقط پس از تکمیل ارزیابی و بازیابی آن.

**فناوری:** Python و FastAPI موجود؛ SQLite برای local، PostgreSQL و object storage خصوصی برای hosted در مرحلهٔ زیرساخت؛ process worker با supervisor. انتخاب SDK/نسخهٔ وابستگی در شروع task با lock موجود بررسی می‌شود؛ افزودن framework عاملیت جدید پیش‌فرض نیست.

**مشخصات:** [الزام‌ها، قیود و معیارهای پذیرش](../specs/2026-12-15-backend-spatial-intelligence-completion.fa.md).

**وضعیت:** برنامه تأیید شد؛ M0 (A01/A02) با [گزارش M0](../../evaluation/backend-intelligence/M0-report.fa.md)، M1 (A03–A08) با [گزارش M1](../../evaluation/backend-intelligence/M1-report.fa.md)، و M2 (B01–B07) با [گزارش M2](../../evaluation/backend-intelligence/M2-progress.fa.md) تکمیل و gate شدند. M3 (C01–C06) با [گزارش M3](../../evaluation/backend-intelligence/M3-progress.fa.md) تکمیل و gate شد؛ M4 تا M6 بازند. مبنای اصلی برنامه: 0.9.0 / `954493d`.

## نتیجهٔ نهایی مورد انتظار

کاربر متن و داده بدهد؛ سامانه مفهوم و قیود را حفظ کند؛ کیفیت/کفایت داده و روش را بسنجد؛ در صورت ابهام سؤال دقیق بپرسد؛ محاسبه را از قابلیت‌های واقعی انجام دهد؛ خروجی غلط را مستقل تشخیص دهد؛ اصلاح محدود با دلیل قابل ارزیابی انجام دهد؛ پاسخ شامل نتایج، حذف‌ها، unknownها، فرض‌ها و شواهد تحویل دهد. تغییر مدل یا frontend نباید قرارداد صحت را عوض کند.

پاسخ درست همیشه فایل یا موفقیت کامل نیست: سؤال، کمبود داده، unsupported، نتیجهٔ جزئی و توقف به علت بودجه هم خروجی‌های معتبر و متمایزند. امتیاز سامانه بر «درستی تصمیم و پاسخ» است، نه صرفاً نرخ پایان موفق اجرا.

## قیود سراسری

- هیچ کد production تا تأیید این برنامه نوشته نمی‌شود. پس از تأیید، برای taskهای داخل دامنه تأیید تکراری لازم نیست؛ gateها با تست/بازبینی طی می‌شوند. تغییر عمدهٔ دامنه یا تصمیم پرهزینهٔ بیرونی به کاربر ارجاع می‌شود.
- TDD: Red مربوط به رفتار → Green حداقلی → Refactor؛ collection error به عنوان Red پذیرفته نیست.
- مسیرهای جدید در اسناد پیشنهادی‌اند؛ عنوان «افزوده خواهد شد» با «موجود است» یکی نیست.
- API و library legacy پیش‌فرض حفظ شوند؛ contract tests پیش از تغییر رفتار الزامی‌اند. تغییر breaking با migration و نسخهٔ مناسب؛ شمارهٔ release از پیش تعهد نمی‌شود.
- هیچ حذف شرط، فرض بی‌سند، پذیرفتن hard failure یا cross-scope access مجاز نیست. unknown به صفر/امن/false قطعی تبدیل نشود.
- goal/plan/data/plugin/prompt/schema نسخه‌دار؛ goal amendment فقط از کاربر مجاز، repair فقط با حفظ هدف. commitهای وابسته اتمیک.
- secrets وارد prompt/log/manifest نشوند؛ data policy برای provider و منبع/خروجی مستقل enforce شود.
- تغییرات فعلی frontend و `scripts/package_frontend.py` و `tests/test_frontend_release_artifact.py` و فایل‌های untracked سایر کارها، متعلق به این برنامه نیستند؛ هیچ revert، staging یا overwrite روی آن‌ها انجام نشود.
- مرجع state اجرای برنامه همین اسناد و شواهد versioned است؛ هیچ تصمیم مهم فقط در chat باقی نماند.
- دامنهٔ همین برنامه ساخت backend و API است؛ UI، استقرار زنده، انتشار و تماس پولی مدل بدون مجوز مستقل انجام نمی‌شوند. کمبود credential یا بودجه نباید با calibration مصنوعی پوشانده شود.

## پنج محور بازبینی ویژه

۱. شرط‌های مرکب، نفی و نقش‌های مبدأ/مقصد در فارسی/انگلیسی: الزام حذف یا جابه‌جا نشود؛ A03/A06/A07.
۲. دادهٔ null، هندسهٔ خراب، واحد/تاریخ/CRS نامعلوم: unknown حفظ و روش نامعتبر متوقف شود؛ B02 تا B07.
۳. تغییر هدف یا پاسخ همزمان با اجرا/لغو: هدف، پلن و خروجی نسخهٔ یکسان داشته باشند؛ A05/C04/D02.
۴. crash یا timeout پس از اثر و پیش از commit: نتیجهٔ نامعلوم replay خودکار نشود؛ D02/D04/E03.
۵. تغییر دسترسی یا provider در run ادامه‌دار: context دیگر یا مقصد جدید بدون مجوز داده مصرف نشود؛ C06/D05/D07/D09.

## ساختار و ترتیب تحویل

| بسته | برنامهٔ تفصیلی | تعداد task | خروجی مستقل |
|---|---|---:|---|
| A | [هدف و ارزیابی](backend-intelligence/a-foundations.fa.md) | ۸ | قرارداد مسئله، coverage صحیح، تغییر هدف اتمیک و validatorهای چهار جریان اصلی |
| B | [دانش داده و روش](backend-intelligence/b-data-methods.fa.md) | ۷ | DatasetRef، کیفیت/معنا/زمان، feasibility و عدم قطعیت |
| C | [تصمیم و گفت‌وگو](backend-intelligence/c-reasoning-dialogue.fa.md) | ۶ | evidence، تصمیم/repair قابل سنجش، پرسش، پاسخ مستند و حافظهٔ محدود |
| D | [اجرای پایدار و عملیات](backend-intelligence/d-runtime-operations.fa.md) | ۹ | worker، scheduler، storage hosted، ACL، budget، replay، telemetry و retention/cache |
| E | [گسترش و تحویل](backend-intelligence/e-domains-release.fa.md) | ۷ | network/raster، اثر جانبی کنترل‌شده، سازگاری و benchmark/rollout |

جمع: **۳۷ task قابل بازبینی**؛ هر task شامل فایل، interface، تست مشخص، رفتار، قیود و شش گام TDD/verification/review/commit است.

## milestoneهای اجرایی و gateها

| مرحله | taskها | پیش‌نیاز | شرط خروج |
|---|---|---|---|
| M0 — مبنا | A01–A02 | تأیید برنامه | baseline قابل تکرار، fixture و schema versioned؛ گزارش شکاف فعلی بدون تغییر معیار به نفع مدل |
| M1 — صحت چهار جریان | A03–A08 | M0 | متن + داده در filter/nearest/distance/ranking به پذیرش مستقل برسد؛ نمونه‌های غلط rejected شوند؛ amendment اتمیک |
| M2 — آگاهی داده و روش | B01–B07 | قراردادهای M0؛ اتصال به M1 | دادهٔ بزرگ reference باشد، واحد/زمان/کیفیت/روش به هدف و ارزیابی وصل شوند |
| M3 — چرخهٔ هوشمند کامل | C01–C06 | M1 و M2 | تصمیم و repair با شواهد، رفع ابهام، پاسخ مستند و حافظهٔ scopeدار کار کنند |
| M4 — قابلیت بهره‌برداری | D01–D09 | قراردادهای M0/M2؛ ادغام پس از M3 | worker و صف مستقل، migration/restore، revoke، budgets و تست خرابی پاس شوند |
| M5 — دامنه‌های بیشتر | E01–E04 | M2 و D01؛ gate نهایی بعد M4 | شبکه و raster در همان goal/evidence/assessment؛ قرارداد legacy و اثر جانبی معتبر |
| M6 — ارزیابی و تحویل | E05–E07 | M1–M5 | benchmark/holdout، load/fault، release candidate و راهنمای S3Geo کامل؛ auto-act فقط با شواهد معتبر |

مسیر بحرانی: A01/A02 → A03/A04/A05 → validators → B → C → ادغام D → E → پذیرش نهایی.
همپوشانی مجاز بعد از تثبیت interfaceها: B01 و D01، validatorهای مستقل، network و raster. قرارداد مشترک یک مالک دارد؛ workers همزمان یک فایل مرکزی را ویرایش نکنند. بازبینی مستقل correctness و security مطابق قواعد پروژه انجام می‌شود؛ موازی‌سازی حق دورزدن وابستگی یا gate نیست.

## واژه‌نامهٔ قراردادهای پیشنهادی

| نوع | حداقل داده و معنای آن |
|---|---|
| ProblemContract | schema_version، goal_id/revision، original_query، requirements، assumptions، ambiguities، measurement و requested_outputs |
| RequirementContract | id، source_span، subject، predicate، unit، method، mandatory و unresolved_slots؛ خروجی مستقیم LLM بدون اعتبارسنجی نیست |
| AcceptanceContract | requirement_id → checkهای نسخه‌دار و producer binding؛ از تعریف خواسته و MethodContract ساخته شود |
| GoalAmendment | actor/scope، question/slot، expected_revision، تغییر صریح و evidence پاسخ کاربر |
| DatasetRef | id/version/content hash، schema/provenance refs و scope؛ مسیر/credential عمومی ندارد |
| DataProfile / BoundProblem | کیفیت exact/sample، اندازه، فیلد/واحد، mappings با evidence و feature identity |
| MethodContract | ورودی/خروجی، واحد/هندسه/CRS/محدودهٔ اعتبار، data requirements، هزینه و side effect، validator |
| FeasibilityAssessment | supported/needs_data/needs_clarification/unsupported به تفکیک requirement، علت و روش‌های معتبر |
| Assessment / OutcomeAssessment | passed/rejected/inconclusive برای check؛ satisfied/unmet/unsupported/unknown در الزام؛ کامل/جزئی از policy محاسبه شود |
| UncertaintyAssessment | uncertainty فهم/داده/روش/محاسبه با روش اندازه‌گیری یا unknown؛ confidence مدل جدا |
| EvidencePacket / EvidenceRef | facts، metrics، unknowns، issue class، requirementها، version و ارجاع immutable؛ projection provider تابع data policy |
| DecisionRecord / PatchAssessment | action، rationale کوتاه، evidence refs، budgets، model/policy version، progress criteria و rejected alternatives ساختاریافته |
| Question / ConversationContext | slot و requirement، expected revision، گزینه/نوع پاسخ، TTL و scope؛ ترجیحات از الزام صریح ضعیف‌ترند |
| Claim / ResultEnvelope | متن/عدد/unit، evidence، limitations، artifacts و coverage؛ status اجرا مستقل از صحت علمی |
| StepRequest / StepOutcome | run/attempt/lease، input refs، capability/version، limits؛ output refs و trace/structured_error |
| Lease / BudgetLedger | owner/fencing/heartbeat و reservation/settlement/price_version؛ حد منابع پیش از اجرا enforce شود |
| RunManifest / ReplayReport | نسخه‌های data/model/prompt/config/plugin/kernel/schema، refs و تفاوت replay؛ secrets ندارد |
| EffectToken / EffectStatus | intent/authorization/idempotency/outbox/receipt و unknown effects؛ ادعای exactly-once عمومی ندارد |
| CalibrationReport / ReleaseReadinessReport | dataset/split/hash، معیارهای ایمنی/کیفیت/هزینه و محدودیت‌ها؛ gate پذیرش همراه evidence |

schema دقیق فیلدها در A02 و task صاحب قرارداد تثبیت و با versioned JSON Schema و contract tests ثبت می‌شود. interfaceهای اسناد بسته‌ها قرارداد برنامه‌اند، نه اعلام وجود کلاس فعلی.

## تصمیم‌های فنی پیشنهادی و دلیل

| تصمیم | انتخاب پیشنهادی | دلیل و هزینه |
|---|---|---|
| بازنویسی | تدریجی، با facade و ports | کاهش ریسک؛ مدتی adapterهای قدیم/جدید همزیست خواهند بود |
| تعریف موفقیت | مستقل از planner | جلوگیری از حذف شرط برای موفق جلوه‌دادن run؛ نیازمند evaluatorهای دامنه‌ای |
| runtime | reuse DagExecutor با مرز عمومی نسخه‌دار | حفظ یک authority؛ تا فراهم‌شدن API هسته، private helper در adapter محدود می‌ماند |
| مدل | اختیاری و provider-neutral | کیفیت از قرارداد و ارزیابی می‌آید؛ adapter به‌تنهایی calibration نیست |
| داده | DatasetRef + batch/اجرای نزدیک داده | هزینهٔ حافظه کمتر؛ lifecycle و ACL پیچیده‌تر می‌شوند |
| ذخیره | local SQLite، hosted PostgreSQL + private object store | آغاز ساده و رشد چندworker؛ نیازمند migration و آزمون parity |
| worker | process مستقل و admission مشترک | timeout و منابع قابل کنترل؛ هنوز معادل sandbox کامل نیست |
| autonomy | قواعد معتبر، سپس مدل کالیبره | رفتار قابل توضیح و خطای کمتر؛ بعضی موارد به سؤال یا توقف می‌رسند |
| حافظه | scoped، opt-out، TTL پیش‌فرض ۳۰ روز | جلوگیری از نشت و ترجیح کهنه؛ retention حقوقی میزبان جدا قابل تنظیم است |
| domain expansion | routing و scientific raster موجود از طریق adapter | جلوگیری از موتور موازی؛ هر قابلیت قبل فعال‌سازی باید validator داشته باشد |

## سناریوهای نهایی الزامی

- [ ] متن ساده بدون مدل و متن مرکب با planner، هر دو به هدف و پذیرش مشترک برسند.
- [ ] هر دو خطای اضافه‌شدن عارضهٔ نامجاز و حذف عارضهٔ مجاز در filter کشف شوند.
- [ ] nearest غلط با فاصلهٔ مثبت، جهت معکوس، tie و threshold مرزی بررسی شوند.
- [ ] ranking بدون وزن/واحد یا با ریسک مفقود موفقیت قطعی نگیرد؛ sensitivity قابل توضیح باشد.
- [ ] دادهٔ خارج از پوشش، تاریخ قدیمی، CRS نامعلوم و هندسهٔ خراب سؤال/هشدار/رد مناسب بگیرند.
- [ ] هدف عوض‌شده توسط کاربر با repair فنی تفکیک و پذیرش آن اتمیک باشد.
- [ ] اصلاح فاقد پیشرفت، loop معنایی و retry غیرموقت متوقف شوند.
- [ ] متن/metadata مخرب نتواند مجوز اجرا یا مقصد provider را عوض کند.
- [ ] revoke و cross-scope در source/artifact/resume/memory/cache رعایت شوند.
- [ ] crash قبل/بعد commit و اثر خارجی و restart باعث replay نامجاز نشود.
- [ ] لغو و timeout worker مسدودکننده پس از تأیید توقف ظرفیت را آزاد کنند.
- [ ] context کند، context دیگر را گرسنه نگذارد و legacy سقف مشترک hosted را دور نزند.
- [ ] درخواست سفر پیاده از فاصلهٔ مستقیم نتیجهٔ زمان سفر نسازد؛ شبکهٔ نامعتبر صریحاً گزارش شود.
- [ ] raster با band/nodata/cloud یا تاریخ نامعتبر تحلیل علمی تأییدشده نگیرد.
- [ ] پاسخ نهایی آمار و دلیل حذف و unknownها را از شواهد accepted بسازد.
- [ ] replay و ارتقای schema/plugin/provider به‌صورت صریح و قابل حسابرسی باشند.
- [ ] نصب wheel خارج checkout، API/library/MCP و رفتار legacy آزموده شوند؛ UI شرط تکمیل بک‌اند نباشد.

## شواهد و تعریف تکمیل

هر task: Red/Green log، تست‌های اجراشده و نشده، diff محدود، قرارداد و یافتهٔ بازبینی. هر milestone: traceability الزام→task→test→artifact و فهرست محدودیت‌ها. محل شواهد قابل commit: `docs/evaluation/backend-intelligence/`؛ دادهٔ خصوصی و credential هرگز commit نشوند.

تعریف تکمیل کل برنامه: تمام R01–R24 شاهد داشته باشند؛ blocker باز در correctness/security نباشد؛ fixture و holdout طبق روش ثبت‌شده ارزیابی شوند؛ load/fault و migration/rollback پاس باشند؛ راهنمای فعال‌سازی و مصرف backend تحویل شود. تعداد تست به‌تنهایی معیار نیست. اگر credential/dataset واقعی/بودجهٔ ارزیابی موجود نبود، task متناظر incomplete اعلام و auto-act غیرفعال می‌ماند؛ mock جای اثبات واقعی را نمی‌گیرد.

تعریف آمادگی انتشار: علاوه بر موارد بالا، شمارهٔ نسخه براساس سازگاری انتخاب، release candidate از checkout پاک ساخته و نصب شود. انتشار PyPI، merge و استقرار با مجوز مستقل کاربر انجام می‌شوند؛ وجود برنامه مجوز انجام این اقدامات نیست.

## برآورد و کنترل دامنه

این کار چندفازی و چندزیرسامانه‌ای است؛ تعهد «یک patch» یا «یک روز» واقع‌بینانه نیست. برنامه عمداً زمان تقویمی ساختگی نمی‌دهد. پس از M0، برآورد هر task بر مبنای baseline، اندازهٔ داده، وضعیت API هسته و زیرساخت میزبان ثبت می‌شود؛ پس از هر milestone بازبرآورد خواهد شد. ترتیب و تعریف پایان اکنون روشن است؛ تاریخ تحویل بدون این داده‌ها قابل اتکا نیست.

ریسک‌های مهم: دامنهٔ آزاد زبان، کمبود ground truth، کیفیت graph/raster، API خصوصی kernel، منابع hosted، قیمت/دسترسی مدل و همزمانی تغییرات سایر جلسات. پاسخ به این ریسک‌ها محدودکردن دامنهٔ گواهی‌شده، evaluation، adapter و feature gate است؛ حذف خاموش الزام‌ها پاسخ قابل قبول نیست.

## وضعیت و نخستین اقدام پس از تأیید

- [x] تأیید کاربر برای اجرای برنامه.
- [x] ایجاد شاخه/worktree جدا از تغییرات فعلی سایر جلسات و ثبت baseline جدید.
- [x] اجرای A01 و A02؛ بدون انتشار و بدون تغییر UI.
- [x] ادامهٔ M1 و M2 مطابق gateها و ثبت شواهد در گزارش‌های هر فاز.
- [x] ادامهٔ M3 و ثبت گزارش gate با شواهد واقعی.
- [ ] ادامهٔ M4 تا M6 مطابق gateها و گزارش پیشرفت مستند؛ درخواست تصمیم فقط برای تغییر واقعی دامنه/قیود یا مجوز بیرونی لازم.

## ماتریس پوشش الزام‌ها

| الزام | taskهای مسئول |
|---|---|
| R01 | A01، A02، A03 |
| R02 | A02، A04، E04 |
| R03 | A05، C04 |
| R04 | A04، A06، A07، A08 |
| R05 | B01، B02، B06 |
| R06 | A03، B03 |
| R07 | A07، B05، B06، E01 |
| R08 | C01، C02 |
| R09 | C03 |
| R10 | A05، C04، C06 |
| R11 | C05 |
| R12 | A02، B02، B07، C05، E05 |
| R13 | A08 |
| R14 | B04، E02 |
| R15 | B06، D01، D07، D09 |
| R16 | D01، D02، D03، D04، E06 |
| R17 | B01، C01، C06، D02، D05، D09 |
| R18 | B01، D03، D04، D09، E06 |
| R19 | B05، E03 |
| R20 | D06، D08 |
| R21 | E01 |
| R22 | E02 |
| R23 | A01، E05، E07 |
| R24 | D04، E04، E06، E07 |

بازبینی پوشش برنامه: هر ۲۴ الزام دارای task است؛ در پنج بسته جمعاً ۳۷ task و تست نام‌دار وجود دارد. A01/A02 با شواهد M0، A03–A08 با شواهد M1 و B01–B07 با شواهد M2 و C01–C06 با شواهد M3 بسته شدند؛ D01 تا E07 بازند. نتیجهٔ gate هر فاز، اثبات صحت قابلیت‌های مراحل بعد نیست.
