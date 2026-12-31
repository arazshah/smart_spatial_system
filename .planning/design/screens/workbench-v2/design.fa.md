# طراحی v2 — استودیوی تحلیل مکانی

**تاریخ:** ۲۰۲۶-۱۲-۱۵
**وضعیت:** prototype بصری تازه ساخته شده؛ بازبینی مستقل ACCEPT برای ارائه به کاربر، تأیید کاربر در انتظار.
**بازخورد مبنا:** کاربر طرح قبلی را بی‌روح و شبیه فرم Bootstrap رد کرد. این سند جایگزین جهت بصری قبلی است؛ تأیید دامنه، قراردادهای علمی و الزامات مسیرها حفظ‌اند. هیچ پذیرش قبلی به این طراحی منتقل نشده است.

مرجع جهت، palette و معیار craft: `docs/redesign-2026-12-14/creative-direction-v2.fa.md`. prototype در همین پوشه ساخته شده است؛ این سند ادعای پیاده‌سازی همه تعامل‌ها یا QA موفق ندارد.

## ترکیب اصلی

هدف، ابزار cloud GIS با نقشهٔ غالب، رنگ هدفمند و جزئیات حرفه‌ای است. روایت نمونه Brooklyn mobility study است؛ fixture صریح، انگلیسی و LTR. نام یا متن فارسی کاربر در محدودهٔ مستقل حفظ می‌شود. پوشاندن برچسب fixture برای شبیه‌سازی production مجاز نیست.

```
Navigation navy | Project breadcrumb / name             Search / Account
                | Context tabs / current action
                | Layers / analysis | Large map         | Inspector
                |                    | Legend + tools   | Run / selection
                | Run/connection state + scoped context
```

ناوبری سرمه‌ای به فضای کار هویت می‌دهد؛ سطح‌های سفید برای خواندن و کار، آبی برای اقدام و teal/amber برای تمایز لایه‌ها. نقشهٔ محلی باید خیابان، آب، پارک و محله را با سلسله‌مراتب آرام نشان دهد؛ overlay ورودی/خروجی و انتخاب feature بالاترین اولویت را دارند. نقشهٔ fixture ابزار توضیح ترکیب و تعامل است، نه نتیجهٔ جغرافیایی معتبر.

دسکتاپ۱۴۴۰: rail ناوبری۸۰px با آیکون و نام، پنل contextual۳۱۰px، inspector contextual شناور۲۷۸px؛ باقی فضا نقشه. این‌ها بازهٔ طراحی‌اند، مقدار نهایی CSS در prototype معیار بررسی است. در۱۲۸۰ inspector جمع‌شونده/شناور با کنترل مشخص؛ در۷۶۸ یک پنل زمینه در هر لحظه؛ در۳۷۵ ناوبری فشرده و Map/Data/Results، با مسیر مستقل Analysis و وضعیت job. پنل غایب در موبایل باید toggle یا نمای معادل واقعی داشته باشد.

## معماری اطلاعات و چهارده نما

| نما | ترکیب و اولویت بصری | اقدام اصلی | حالت‌ها و قیود |
|---|---|---|---|
| Welcome | برند و معرفی کوتاه فضای خصوصی؛ تصویر نقشهٔ کم‌جزئیات‌تر به‌عنوان زمینهٔ هویت، بدون داشبورد شکست‌خورده | Sign in | loading/signed-out؛ membership unknown بدون Create account؛ بدون Failed تحلیل |
| Identity | قاب هویت هم‌سبک، فرم/پیام متمرکز و یک visual cartographic کنترل‌شده؛ نه فرم default provider | Continue / Recover / Verify | Sign in،Create account یا Request access طبق policy،Recover password،Verify email،Expired link،Error؛ بدون ارسال رمز/ایمیل واقعی prototype |
| Projects | عنوان، جست‌وجو و sort کوتاه؛ فهرست پروژه با نام/توضیح/آخرین فعالیت معتبر و preview نقشه در صورت پشتیبانی | Create project | list/empty/loading/error/no-match؛ search scope صریح؛ عدد حدسی ممنوع |
| Data | catalog جدول‌مانند با icon نوع، metadata و انتخاب ردیف؛ preview در drawer contextual | Add data | filter kind/search/empty/error؛ allowed/denied/unknown؛ نمونه و total جدا |
| Add data | dialog/drawer روشن و ساده، drop area بدون سه عنوان تکراری؛ راهنمای فرمت متناسب | Choose file / Add data | validation/upload/processing/ready جدا؛ invalid ZIP/CSV/size/quota کنار فایل و حفظ selection؛ اتصال خارجی فقط مجاز |
| Inspect | نقشه و attribute sample در vector؛ metadata/raster preview امن در raster؛ اطلاعات readiness کنار انتخاب | Use for analysis | sample/count محدود؛ CRS/bounds/band unknown آشکار؛ بدون imagery جعلی برای metadata |
| Analysis | query خوانا، ورودی‌های انتخاب‌شده و نقش‌ها در یک گروه؛ پارامتر فقط مرتبط؛ plan خواندنی پیش از Run | Preview plan، سپس Run analysis | draft/validating/invalid/stale/ready/submitting؛ نقش/band/units/CRS unsupported با دلیل مسدود؛ shared guard |
| Execution | run context در پنل و نقشه/نتیجهٔ قبلی با label درست؛ وضعیت job و connection در دو ردیف مستقل | Open results یا Observe status | queued/running/succeeded/failed/cancelled سرور؛ offline/status-unknown/reconnecting مستقل؛ cancel فقط API واقعی |
| Map | نقشه بیشترین وزن؛ Layers contextual، toolbar کوتاه، legend و inspector انتخاب | Fit / Select feature | no-data/loading-data/ready/basemap-unavailable/layer-error/empty-result؛ visibility/order/style واقعی |
| Results | پاسخ کوتاه و مرتبط؛ تب‌های Map/Table/Files فقط براساس خروجی واقعی؛ Advanced کم‌وزن | Inspect result / Download file | text-only/empty/partial/warnings؛ selection مشترک map/table و type واقعی فایل؛ fixture نتیجه backend نیست |
| History | فهرست runهای scoped با زمان/status/input واضح، search/filter و pagination طبق API؛ جزئیات در drawer | Open run | empty-project/no-match/loading/error/unavailable binding؛ global limited جدا؛ run again اجرای تازه |
| Account | نام/هویت و عمل‌های معتبر میزبان؛ Security/Usage/Connections گروه‌بندی‌شده و developer tools جدا | Open account / Sign out | expired/forbidden/unavailable؛ logout واقعی و پاک‌سازی scope؛ token در prototype دریافت نشود |
| Preferences | فرم کوتاه تنظیم‌های واقعاً مؤثر؛ panel/display/time zone، Save روشن | Save preferences | dirty/saved/storage-unavailable؛ persistence غیرحساس و scoped؛ هیچ JSON editor عمومی |
| Capabilities | فهرست خواندنی نوع عملیات/ورودی/خروجی و reason readiness؛ diagnostics جدا و permission-gated | View details | allowed/denied/unknown؛ runtime health با model readiness یکی نیست؛ admin مستقل حفظ |

## دستور زبان بصری

- پایه: nav#132c45؛ action#2962e8؛ teal#087f8c؛ amber#d79a2b؛ panel#fff؛ text#172e44؛ muted#607285. map کم‌اشباع زیر overlay می‌ماند. amber برای متن روی سفید مناسب نیست؛ رنگ و نام همیشه همراه‌اند.
- Manrope محلی۴۰۰/۶۰۰/۷۰۰؛ label عملیاتی۱۴px و متن۱۴–۱۶px؛ heading اصلی۲۴–۲۸px. uppercase فراوان و monospaced micro-label کنار گذاشته شود.
- Lucide static۰٫۴۶۸٫۰ محلی؛ یک stroke family؛ آیکون nav۲۰،control۱۸،status۱۶px. آیکون decorative aria-hidden و icon-only button دارای accessible name.
- فاصله۴/۸/۱۲/۱۶/۲۴/۳۲؛ label-to-input ثابت؛ نوع یکسان control padding یکسان. hierarchy با proximity و tone ساخته شود؛ نه border همه‌جا.
- radius۶/۱۰/۱۶ متناسب با نقش؛ shadow فقط popover/dialog/panel شناور. fixed sidebar و map با shadow تزئینی پوشیده نشوند.
- hover/pressed/selected/focus/loading/disabled/danger از یک خانواده؛ disabled همراه توضیح قابل دسترسی. focus ring هم در nav تیره و هم در سطح سفید دیده شود.
- motion۱۲۰–۱۸۰ms برای بازشدن پنل یا تغییر view؛ loading مرتبط با کار واقعی؛ reduced-motion به show/hide فوری تبدیل شود.

## قراردادهای اعتماد که از طرح پیشین حفظ می‌شوند

1. ورودی تحلیل صریح و قابل مشاهده است؛ اولین فایل پروژه یا نام فایل مرجع انتخاب علمی نیست. NDVI/red/NIR از پرسش حدس زده نمی‌شود. band1-based تنها از metadata معتبر یا انتخاب صریح کاربر می‌آید.
2. هر تغییر query/input/role/band/parameter/unit/CRS، preview را stale می‌کند؛ پاسخ دیررس با revision رد می‌شود. Run و Ctrl/Cmd+Enter یک guard مشترک session/project/input/validation/busy دارند.
3. hosted schema فعلی mapping/roles/measurement CRS را کامل منتقل نمی‌کند؛ گرفتن فیلد و حذف خاموش آن ممنوع است. کنترل unsupported با دلیل روشن، بدون submit علمی نادرست. قرارداد U مستقل معتبر حفظ شود.
4. job status از سرور است؛ network timeout/504 یا قطع polling برابر Failed/Cancelled نیست. retry submit نامطمئن همان idempotency key دارد؛ اجرای عمدی تازه key تازه می‌گیرد.
5. history پروژهٔ خالی با global fallback پر نمی‌شود. project binding نامعتبر حالت unavailable دارد؛ Limited account history نمای جدا و محدود است.
6. raster metadata جای تصویر نیست؛ preview.png فقط با bounds/CRS معتبر georeference می‌شود. basemap با HTTP200 تصویر خطا آماده تلقی نمی‌شود.
7. فایل با name/MIME/size/status واقعی؛ HTML به‌عنوان active same-origin باز نمی‌شود؛ streaming و downloadSink و memory limit فعلی حفظ می‌شوند.
8. draft حساس فقط حافظه scoped همان هویت/پروژه؛ expired بدون unload حفظ و logout/account-change پاک می‌کند. refresh یا redirect تمام‌صفحه حفظ draft را تضمین نمی‌کند. localStorage محل token/password/file/geometry/query نیست.
9. unknown capability در hosted اجازه نیست؛ UI policy جای مجوز سرور را نمی‌گیرد. account/session/membership و async/history/raster/download از adapter محدود و versioned می‌آیند؛ component namespace را انتخاب نمی‌کند.

## هویت و فرم‌های تنظیمات

Identity همان typography/palette/button grammar را دارد؛ sign-in،recovery،verification و لینک منقضی جدا طراحی می‌شوند. در hosted action از میزبان می‌آید، return_to محلی معتبر است و unknown membership CTA ثبت حساب ندارد. self-hosted بی‌هویت در حلقه ورود S3Geo قرار نمی‌گیرد.

فرم‌های upstream مجاز به شکل typed control طراحی شوند: boolean→switch/checkbox،enum→select/radio،number→number+unit،list→multi-select/repeater،object→fieldset،secret→password با وضعیت نگهداری. مدیر یا کاربر نباید برای مسیر عادی JSON بنویسد. raw/advanced خواندنی در صورت مجوز با فرم عادی یکی نیست.

الحاقیه۶٫۱ سند مکمل، بازطراحی dashboard/admin S3Geo و جایگزینی JSON settings را به میزبان می‌سپارد. این دور prototype upstream دامنهٔ ساخت admin را گسترش نمی‌دهد؛ tokens/primitives و قواعد typed form برای آن قابل انتقال و dependency در تحویل ثبت می‌شوند. هیچ API یا مجوز مدیریتی جدید از این طراحی استنباط نمی‌شود.

## پذیرش و شواهد لازم برای v2

- بازبین ظاهر را در screenshot واقعی مرورگر می‌سنجد: نقشهٔ غالب، palette متناسب، icon family، baseline typography، spacing و عمق؛ نبود overflow به‌تنهایی pass بصری نیست.
- حداقل مسیر Map → Layers → feature selection → Results و Data → Inspect → Analysis → preview/stale در prototype قابل تعامل باشد؛ کنترل ظاهراً فعال بی‌عمل نباشد.
- همه۱۴نما و stateهای لازم فهرست و طراحی شده‌اند؛ QA مشخص می‌کند کدام رفتار در prototype اجرا و کدام فقط spec است. هیچ ادعای blanket560test برای semantics داده نمی‌شود.
- نماهای۳۷۵×۸۱۲touch،۷۶۸×۱۰۲۴،۱۲۸۰×۸۰۰،۱۴۴۰×۹۰۰ و۱۹۲۰×۱۰۸۰؛ keyboard،dialog focus/Escape/restore،reduced-motion و zoom بررسی و محدودیت‌های واقعی ثبت شوند.
- screenshot success/empty/loading/error و دست‌کم Map/Analysis/Identity/Projects ثبت؛ نقاط ضعیف و تغییرهای ناشی از نقد معلوم باشند.
- tokens و assets بدون تکیه بر CDN ناشناخته؛ font/icon source/license ثبت. asset prototype به معنی سازگاری archive/CSP production نیست؛ آن مرحله جدا آزموده می‌شود.
- پذیرش مستقل v2 و سپس تأیید بصری کاربر؛ بعد plan و production build. انتشار و live تنها با شواهد و مجوز متناظر گزارش می‌شوند.
