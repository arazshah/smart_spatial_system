# QA نمونه طراحی Cartographic Studio v2 — ۲۰۲۶-۱۲-۱۵

این سند فقط نمونه بصری جدید است. کاربر نسخه نخست را از نظر بصری رد کرد؛ پذیرش بازبین آن نسخه به این نسخه منتقل نمی‌شود. آزمون محصول واقعی، انتشار و live هنوز انجام نشده‌اند.

## محیط و روش
Chromium1259، Node24.20.0، CLI Playwright نصب‌شده با config محلی؛ سرور static روی127.0.0.1:4180 فقط .planning/design را سرو می‌کند. API، tileprovider، login و computation به این prototype متصل نیست. Manrope و Lucide و نقشه fixture از assetهای محلی بارگذاری می‌شوند. Snapshot قبل تعامل UI بررسی شد؛ scan هندسی با render نمونه و مرورگر اجرا شد.

## چیدمان و runtime
۱۴نما ×۸state ×۵viewport برابر560render در نسخه نهایی: **صفر overflow بدنه/پوسته و صفر pageerror**. ابعاد375×812،768×1024،1280×800،1440×900،1920×1080. اسکرول داخلی جدول مجاز و از overflow پوسته جداست. عکس نهایی5نمایdesktop و3نمایmobile در evidence-v2 است.

عدد560 صرفاً تعداد ترکیب‌های render و بررسی هندسه/JS است؛ 560 تست پذیرش یا اثبات semantics همه حالات نیست. Identity وضعیت‌های sign-in/request-access/create-account/recover/verify/link-expired جدا دارد؛ error/expired/denied/unknown/offline/loading notice مشخص‌اند. Empty در Data/History/Results/Map متن و اقدام اختصاصی دارد؛ loading لیست با skeleton ردیف و map با skeleton نقشه فرق دارد. برخی stateهای کم‌ربط در صفحات اطلاعاتی همچنان نمایش fallback طراحی‌اند؛ server acceptance ادعا نمی‌شود.

## رفتارهای آزموده‌شده
| سناریو | نتیجه واقعی |
|---|---|
| Layer visibility | toggle access areas، SVG group coverage واقعاً display:none شد |
| Labels | گروه map-labels واقعاً پنهان شد |
| Collapse desktop | پنل لایه‌ها بسته و با Open data and layers باز شد |
| Layer order | outputs above inputs؛ ترتیب SVG group مطابق انتخاب تغییر کرد |
| Layer style | رنگ خروجی انتخاب‌شده rgb(8,127,140) روی group اعمال شد |
| Explicit input + Preview | پیش از preview Run disabled؛ پس از ورودی صریح و preview enabled |
| Stale | تغییر query پس از preview، Run disabled |
| Expired + Ctrl+Enter | همان guard؛ submit انجام نشد، Run disabled |
| Draft فارسی | `Changed پرسش فارسی` پس از انقضا/بازیابی همان tab حفظ شد |
| Dialog | focus داخل؛ پس از12Tab داخل؛ Escape بست؛ focus به trigger برگشت |
| Raster filter | فقط1ردیف raster؛ Inspect metadata-only، هیچ vector imagery به آن نسبت داده نشد |
| Invalid file | فایل .shp تنها خطای مرتبط با format/ZIP گرفت؛ ready/upload موفق اعلام نشد |
| حفظ انتخاب فایل | spatial-invalid.shp پس از state=error هنوز انتخاب‌شده بود؛ هیچ byte ارسال نشد |
| Touch375 | context isMobile/hasTouch؛ tap لایه‌ها و close و رفتن Results موفق |
| Reduced motion | emulateMedia reduce فعال؛ transitionها غیرفعال می‌شوند |
| Asset loading | Manrope بارگذاری شد و تصویر خراب در Map نبود |

## اصلاح‌های QA
- min-width صفحه flex با banner در375/768 باعث overflow table/settings می‌شد؛ عرض صفحه و min-width فرزندان اصلاح شد، clipping عمومی body اضافه نشد.
- selector کلی project-art img و result-map-preview img به icon داخل button هم می‌خورد؛ به >img محدود و تصاویر تازه جایگزین شدند.
- map SVG در portrait letterbox داشت؛ preserveAspectRatio slice و marker با target44px اصلاح شد.
- collapse پنل با display:none باعث قرارگرفتن Map در track0 می‌شد؛ grid-column صحیح و موقعیت reopen اصلاح شد؛ test واقعی click پاس شد.
- selectors آزمون getByLabel در wrapper label شامل options، match نمی‌شدند؛ selector role/name از snapshot جایگزین شد. این خطای orchestration بود، نه اثبات نقص label محصول.
- تست upload ابتدا از Buffer تعریف‌نشده در sandbox CLI استفاده کرد؛ با فایل fixture محلی تکرار و نتیجه بالا ثبت شد.

## کنتراست tokenهای مصرف‌شده روی سفید
ink#172e44=13.90، muted#607285=4.95، action#2962e8=5.24، teal#087f8c=4.75، amber-text#9a6511=4.95، nav#132c45=14.25. amberfill#d79a2b فقط highlight مکانی، نه متن کوچک روی سفید. این محاسبه انطباق کامل WCAG نیست؛ تمام nativecontrol/disabled/focus و opacity نهایی در محصول واقعی باید آزموده شوند.

## حدود شواهد
screen-reader و browserzoom واقعی200% در این نسخه اجرا نشده؛ device فیزیکی، performance محصول و داده بزرگ، OIDC/SMTP، raster واقعی، tile HTTP200 error، submit/job/poll/idempotency واقعی، دانلود streaming و CSP/archive هنوز مرحله implementation/QA واقعی‌اند. نمونه SVG عمداً geographic truth/OSM یا خروجی محاسبه نیست. ترجیحات این prototype در حافظه‌اند؛ ذخیره بلندمدت/identity واقعی ندارند. source/data/code نمونه به محصول نهایی منتقل نمی‌شود.

## بازتولید
از ریشه: `python -m http.server 4180 --bind 127.0.0.1 --directory .planning/design`، سپس `/screens/workbench-v2/prototype.html`. دکمه Design preview برای screen/state/profile؛ همه مسیرهای روزمره نیز navigation واقعی نمونه دارند. script syntax با `node --check .planning/design/screens/workbench-v2/prototype.js` پاس شد. build frontend محصول دوباره اجرا نشد، زیرا production code تغییر نکرده است.

## بازبینی هدف لمس پس از نقد نهایی
دکمه‌های موبایل و hit area ابزار نقشه/پنل به44×44px افزایش یافتند؛ icon تصویری18px باقی می‌ماند. بررسی375px روی دکمه‌های قابل‌مشاهده۱۴صفحه و پنل لایه باز تکرار شد؛ نتیجه نهایی: buttonهای قابل‌مشاهده۱۴صفحه در375px با small=[] و overflows=[]؛ پنل لایه باز panelSmall=0. حساب در موبایل از avatar بالای صفحه نیز در دسترس است. این بررسی automated bounding box جای آزمون فیزیکی یا معیار همه link/inputهای ممکن را نمی‌گیرد.
