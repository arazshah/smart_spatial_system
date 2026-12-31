# Design Gate v2 — استودیوی نقشه‌نگاری

**Verdict نهایی مستقل:** ACCEPT
**تاریخ:** ۲۰۲۶-۱۲-۱۵
**دامنه:** آمادگی طراحی/prototype v2 برای ارائه و تصمیم بصری کاربر.
**تأیید کاربر:** در انتظار؛ این verdict جای رضایت کاربر را نمی‌گیرد.
دورهای NEEDS CHANGES پایین سابقه اصلاح‌اند؛ نتیجه نهایی در پایان آمده است. پذیرش قدیمی v1 همچنان superseded است.

**تاریخ:** ۲۰۲۶-۱۲-۱۵
**وضعیت دور اول:** NEEDS CHANGES؛ بازبینی اولیه تصویر Map و کد، QA و نماهای تکمیلی در جریان‌اند.
**پذیرش قبلی:** superseded؛ کاربر طراحی قبلی را رد کرده است. پذیرش فنی دور قبل به v2 یا رضایت بصری کاربر منتقل نمی‌شود.

## خوانش واقعی تصویر

تصویر `evidence-v2/map-desktop.png` در مرورگر ابزار تصویر دیده شد؛ این قضاوت صرفاً از HTML یا فهرست stateها استخراج نشده است. در نگاه نخست ابزار GIS شناخته می‌شود: نقشه لنگر اصلی است، ناوبری سرمه‌ای قاب ثابت می‌سازد، پنل لایه سفید آرام است و teal/amber نقش مکانی دارند. Manrope و آیکون‌های Lucide هماهنگ، خط مبنا و فاصله گروه‌ها نسبت به نمونه ردشده بسیار حرفه‌ای‌ترند. ویرایش دوم از gallery فرم عمومی فاصله گرفته است.

**امتیاز اولیه هویت بصری: ۷ از ۱۰.** تفاوت فعلی صرفاً افزودن رنگ یا icon نیست؛ ترکیب شهری، legend و contextual layers به کار هویت می‌دهند. کیفیت تصویر Map برای ادامه پالایش مناسب است؛ پذیرش همه نماها هنوز صادر نمی‌شود.

## موارد لازم برای اصلاح یا اثبات

۱. **HIGH — خوانایی متن عملیاتی زیر جهت تأییدشده تیم است.** در CSS label هویت۱۲، nav۱۰، جست‌وجو۱۲، metadata لایه۱۰–۱۱ و کنترل‌های موبایل۹–۱۱px دارند. در تصویر، توضیح لایه و برچسب‌های کنترل ظریف و ریزند. دستور مأموریت متن عملیاتی معمولاً۱۴–۱۶px و عدم تکیه بر۱۰px است. label/field/query/button/layer name باید دست‌کم۱۴ و helper معمولاً۱۲–۱۳ باشد؛ annotation نقشه می‌تواند کوچک‌تر بماند. تراکم screenshot نباید به بهای خواندن روزمره باشد.

۲. **HIGH — مرجع palette/typography با فایل مصرفی یکی نیست.** سند جهت nav#132c45/action#2962e8/text#183247/muted#5b6b7b و radius۸/۱۲/۱۶ دارد؛ CSS nav#142e46/blue#285fe0/ink#172e44/muted#607285 و radius۶/۱۰/۱۶ مصرف می‌کند. fallback فونت نیز در سند system-ui و در CSS Segoe UI است. ظاهر فعلی الزاماً بد نیست؛ تیم باید palette نهایی را یک مرجع کرده و کنتراست را بر همان مقادیر محاسبه کند. نقش subtle#7b8998 برای متن کوچک ضروری روی سفید مناسب نیست و باید بررسی شود.

۳. **MEDIUM — رقابت دو اقدام اصلی در سطح نقشه.** کارت شناور بزرگ «From data to a decision» یک Build an analysis آبی دارد و query dock هم Build analysis آبی. هر دو به یک مرحله می‌روند، ولی کارت بخش مهمی از overlay تحلیلی را می‌پوشاند. یک اقدام اصلی بماند؛ کارت onboarding پس از شروع کار جمع/حذف یا به راهنمای زمینه‌ای کم‌وزن تبدیل شود. این مسئله preference محض نیست: نقشه باید سطح اصلی بررسی نتیجه باشد.

۴. **HIGH پیش از verdict نهایی — رفتار ابزارهای map و حالت‌ها.** کد اولیه visibility/labels/opacity بیشتر ظاهر کل نقشه یا toast را تغییر می‌دهد؛ برچسب fixture به‌تنهایی مجوز کنترل بی‌عمل نیست. visibility باید geometry همان لایه، labels باید labelها، opacity باید overlay منتخب را تغییر دهد. guard علمی، حفظ draft، profile denied/unknown و حالت‌های no-data/basemap-unavailable باید در QA v2 بررسی شوند. root در حال اصلاح این حوزه است؛ این گزارش شکست نسخه نهایی هنوز نساخته‌شده را ادعا نمی‌کند.

۵. **HIGH پیش از verdict نهایی — انسجام دیگر نماها و موبایل.** تصویرهای Projects،Data،Analysis،Results،Identity و۳۷۵/۷۶۸/۱۲۸۰/۱۹۲۰ لازم‌اند. یک Map زیبا و فرم‌های عمومی در سایر مسیرها پاسخ بازخورد کاربر نیست. touch target و readable typography و عدم پوشاندن query/job/layer controls در موبایل باید بررسی شوند.

## نقاط مثبت حفظ‌شدنی

- ترکیب نقشه‌محور و هویت navy/blue/teal/amber متناسب با cloud GIS است.
- icon family، سایه محدود شناور و نظم پنل‌های سفید با زبان استودیو همخوان‌اند.
- fixture روی layer/legend/map credit مشخص است؛ basemap یا نتیجه علمی واقعی ادعا نشده است.
- جهت LTR و جداسازی داده فارسی، adapter/identity boundary و قراردادهای علمی در سند حفظ شده‌اند.

## حدود این بازبینی

در این دور review code و تصویر Map انجام شده؛ QA مرورگر v2، contrast همه کنترل‌ها و دیگر نماها هنوز دریافت نشده است. verdict نهایی، در صورت صدور، آمادگی طراحی برای ارائه به کاربر را می‌سنجد؛ تأیید خود کاربر، frontend تولید، packaging، staging و live نیست.

## دور دوم — بررسی چندنما و موبایل

تصاویر Map،Projects،Analysis،Results،Identity در دسکتاپ و Map/Analysis/Identity در موبایل واقعاً مشاهده شدند. Map اکنون یک CTA اصلی در query dock دارد و کارت راست نقش Selected output گرفته است؛ رقابت اقدام‌های اصلی رفع شده. labelهای فرم و متن عملیاتی بزرگ‌تر شده‌اند. Projects با thumbnail مکانی، Analysis با برنامه مرحله‌ای و Identity با panel نقشه تیره همان زبان بصری را ادامه می‌دهند؛ این نسخه یک صفحه زیبا و بقیه فرم عمومی نیست.

**امتیاز بصری به‌روز: ۸ از ۱۰.** تفاوت navy rail، فضای سفید، نقشه شهری آرام و overlayهای معنایی، هویت کاربرد را مشخص می‌کند. Manrope و Lucide به جزئیات نظم می‌دهند؛ این امتیاز رضایت یا تأیید کاربر نیست.

### موانع باقیمانده در تصویر/کد دریافتی

- **HIGH / Results:** در `results-desktop.png` آیکون arrow-up-right دکمه Explore on map به اندازه خود preview تصویر بزرگ شده و متن دکمه بریده است. علت `.result-map-preview img` روی همه descendants است؛ selector باید image مستقیم (`>img`) را هدف بگیرد و icon اندازه ثابت داشته باشد. نتیجه، هم screenshot و هم رفتار دکمه، دوباره بررسی شود.
- **MEDIUM / Identity موبایل:** Design preview نزدیک سطر اول hero قرار گرفته و محدوده headline را اشغال می‌کند. ابزار review باید در ناحیه مستقل بالایی قرار گیرد و عنوان را نپوشاند.
- **MEDIUM / Map موبایل:** متن Choose analysis inputs explicitly در input tag نصفه قطع می‌شود. label کوتاه «Choose inputs» با معنای روشن و توضیح کامل در نام/کمک قابل‌دسترسی بهتر است.
- **HIGH / حالت‌های اختصاصی:** `empty()` در نسخه کد بررسی‌شده برای همه viewها Create project پیشنهاد می‌کند؛ empty Data/History/Results اقدام متفاوت دارد. همچنین Identity در special render حالت عمومی error/expired/denied/unknown را نادیده می‌گیرد. باید حداقل stateهای اصلی مرتبط طراحی شوند یا inventory دقیق نشان دهد کدام فقط spec است؛ scan هندسی۵۶۰ به معنی پوشش معنایی۵۶۰ حالت نیست.

رفتار controls نقشه با SVG groups در حال اصلاح/QA توسط root است؛ verdict نهایی تا دریافت شواهد همان نسخه صادر نمی‌شود. پروژه thumbnail giant icon که در نسخه نخست گزارش شد در تصویر جدید اصلاح شده است.


## نتیجه نهایی v2 — بازبینی مستقل

### Verdict: ACCEPT

**AI Generic / هویت بصری: ۸ از ۱۰.** معیار این پذیرش صرفاً وجود state، نبود overflow یا افزودن آیکون نیست. هشت تصویر واقعی مرورگر شامل Map/Projects/Analysis/Results/Identity دسکتاپ و Map/Analysis/Identity موبایل مشاهده شدند؛ سه تصویر اصلاحی Results/Identity mobile/Map mobile دوباره و Map mobile پس از اصلاح hit area نیز بررسی شد. v2 اکنون ترکیب قابل‌شناسایی یک استودیوی GIS دارد: نقشه شهری لنگر اصلی، navy rail قاب ثابت، سطوح سفید منظم، teal/amber معنایی و Manrope/Lucide هماهنگ. Projects،Analysis،Results و Identity همین زبان را ادامه می‌دهند. نسخه قبلی این کیفیت را نداشت؛ verdict حاضر از ابتدا و براساس خروجی تازه صادر شده است.

### بسته‌شدن نقدهای این دور

- متن عملیاتی/label/query/layer names خواناتر شده‌اند؛ اندازه‌های کوچک عمدتاً helper یا annotation هستند. action اصلی نقشه اکنون Build analysis در query dock است؛ inspector راست Selected output با اقدام ثانویه دارد.
- مرجع جاری `.planning/design-config.md` و design v2 با tokenهای مصرفی nav#132c45/action#2962e8/ink#172e44/muted#607285 و radius۶/۱۰/۱۶ همسو شده‌اند؛ subtleness متن با muted خواناتر جایگزین شده است. اعداد اولیه creative-direction پیشنهاد اولیه‌اند و نباید مرجع CSS محصول نهایی محسوب شوند.
- آیکون عظیم Results ناشی از selector descendant رفع شده و در تصویر تازه دکمه Explore on map اندازه درست دارد. Design preview موبایل دیگر headline هویت را نمی‌پوشاند. input tag موبایل «Choose inputs» کامل دیده می‌شود.
- visibility/labels/opacity و layer order/style به گروه‌های SVG fixture متصل شده‌اند؛ root در QA تغییر geometry/style واقعی نمونه، collapse/reopen و selection را ثبت کرده است. fixture همچنان نتیجه backend یا نقشه معتبر جغرافیایی معرفی نمی‌شود.
- Empty در Data/History/Results/Map و loading لیست/نقشه تفکیک شده‌اند؛ Identity نیز noticeهای مرتبط دارد. QA صریحاً stateهای fallback و حدود semantics را جدا کرده است.
- hit area دکمه‌های موبایل و ابزار نقشه/پنل به۴۴×۴۴ رسیده است؛ root bounding box دکمه‌های قابل‌مشاهده۱۴صفحه در۳۷۵ و پنل لایه باز را بدون target کوچک و بدون overflow گزارش کرد. آیکون تصویری کوچک‌تر باقی مانده و تصویر Map mobile پس از این اصلاح همچنان متعادل است. این نتیجه شامل همه link/inputهای ممکن یا دستگاه فیزیکی نیست.

### شواهد اعتماد و دسترس‌پذیری

گزارش `prototype-v2-qa.fa.md` خوانده شد:۵۶۰ ترکیب render در پنج viewport بدون overflow پوسته و pageerror؛ guard/preview/stale و Ctrl+Enter هنگام انقضا، draft فارسی پس از بازیابی همان tab، dialog با focus/۱۲Tab/Escape/restore، raster metadata-only، خطای فایل .shp و حفظ selection، touch شبیه‌سازی‌شده و reduced motion ثبت شده‌اند. این reviewer خواندن کد، بررسی تصویر و ارزیابی گزارش را انجام داده است؛ اجرای مجدد مستقل تمام QA را ادعا نمی‌کند.

کنتراست tokenهای مصرفی روی سفید در گزارش: ink۱۳٫۹۰، muted۴٫۹۵، action۵٫۲۴، teal۴٫۷۵، amber-text۴٫۹۵ و nav۱۴٫۲۵؛ amberfill صرفاً لایه مکانی است. زوج‌های اصلی متن خوانا هستند، اما این سنجش محدود انطباق کامل WCAG نیست.

### مرز پذیرش

این **ACCEPT** یعنی طراحی v2 کیفیت و انسجام کافی برای ارائه به کاربر و تصمیم بصری او دارد. تأیید کاربر هنوز دریافت نشده و از پذیرش دامنه یا Gate v1 استنباط نمی‌شود. build/فرانت واقعی، host integration، OIDC/SMTP، raster واقعی، tile HTTP200-error، job/poll/idempotency واقعی، دانلود streaming، archive/CSP، staging، انتشار و live در این نمونه اثبات نشده‌اند. screen reader، browser zoom واقعی۲۰۰٪، performance/data بزرگ و کنترل کامل محصول واقعی، وظایف مراحل implementation/QA باقی می‌مانند.

هیچ مانع مهم دیگری برای ارائه همین طراحی به کاربر باقی نمانده است. پس از تصمیم بصری کاربر، plan تولید باید از v2 و قراردادهای علمی معتبر مشتق شود؛ HTML/CSS/fixture این prototype نباید به‌عنوان frontend نهایی بسته‌بندی یا معرفی شود.
