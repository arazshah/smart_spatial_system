> **Superseded — رد بصری کاربر در۲۰۲۶-۱۲-۱۵.** جهت فعال در `../workbench-v2/` است. این سند برای تاریخچه تصمیم نگه داشته شده و مبنای implementation نیست.

# طراحی جامع workbench
وضعیت در ۲۰۲۶-۱۲-۱۵: بازبین مستقل design-critic نتیجه ACCEPT برای طراحی/prototype داده است؛ تأیید طراحی کاربر هنوز در انتظار است. گزارش: docs/redesign-2026-12-14/design-gate.fa.md. Prototype ابزار بازبینی است و هیچ API واقعی فراخوانی نمی‌کند.

## معماری و تصمیم
مسیر پروژه ← داده ← بررسی ← تحلیل ← نتیجه در پوسته ثابت. React/Vite/Leaflet حفظ می‌شود. تعویض framework ریسک مهاجرت بی‌فایده دارد؛ وصله CSS فعلی نیز وضعیت و scope را حل نمی‌کند. انتخاب: تفکیک feature و domain adapter مشترک hosted/self-hosted.

```
Brand | Project context                         Account
Navigation | Data/layers | Map/work area | Results (collapsible)
           | Query and execution state in main flow
```
دسکتاپ nav 192px؛ data 280px؛ inspector 320px؛ زیر 1280 inspector overlay با close و focus management، در 768 nav افقی و پنل‌ها تب؛ 375 یک نمای Map/Data/Results و دسترسی Analysis و job. پنل‌ها در محصول قابل‌جمع و عرض محدود 240–400px. در prototype layout ساده‌تر است و panel resize شبیه‌سازی نمی‌شود.

## مسیرها و حالت‌ها
همه نماها در prototype از Screen و State انتخاب می‌شوند؛ profile مستقل/hosted نیز کنترل دارد. داده با Prototype fixture نشان‌گذاری شده است.

| نما | اقدام اصلی | حالت‌های اختصاصی |
|---|---|---|
| Welcome | Sign in | signed-out/session loading؛ عضویت unknown بدون CTA |
| Identity | مسیر میزبان | Sign in/Create account/Request access/Recover/Verify/Expired؛ بدون رمز واقعی |
| Projects | Create project | list/search/empty/loading/error |
| Data | Add data | catalog/filter/denied/unknown |
| Add data | Validate file | validation/upload/processing/ready؛ ZIP/CSV/raster |
| Inspect | Use for analysis | vector sample/raster metadata؛ counts نامعلوم جعل نشود |
| Analysis | Preview plan | explicit input/role/band/unit/CRS؛ draft/stale/ready |
| Execution | Observe job | queued/running/terminal؛ offline جدا؛ cancel تنها با ack |
| Map | Fit layers | no-data/layer-error/basemap unavailable/empty result |
| Results | خروجی واقعی | Summary/Table/Files؛ partial/text-only/empty |
| History | Open run | project scope/search/page/empty/unknown mapping |
| Account | Open host account | session expired/forbidden؛ local validated return |
| Preferences | Save preferences | effective only؛ no secret persistence |
| Capabilities | بررسی محدودیت | allowed/denied/unknown؛ diagnostics مجوزدار |

## قرارداد تعامل
تغییر query/input/role/band/units/CRS، preview را stale می‌کند. پاسخ دیررس بر پایه revision رد شود. Run و shortcut یک guard مشترک دارند. timeout submit به job failed تبدیل نشود؛ retry با همان idempotency key. تغییر پروژه نتیجه قبلی را پاک/تفکیک می‌کند. History بدون project_id معتبر global با label روشن می‌ماند. raster metadata تصویر نیست؛ preview.png تنها با bounds/CRS معتبر در map.

## مرز میزبان و حفظ کار
session lifecycle، membership، capabilities، quota، provider readiness، basemap، async job، scoped history و artifacts از adapter. unknown در hosted مجوز نیست. هیچ فرم identity هسته token/password نمی‌گیرد. draft تنها حافظه در نسخه اول؛ logout/account switch آن را پاک کند؛ expired همان نشست آن را نگه دارد. preferences غیرحساس قابل‌ذخیره user scoped؛ fallback مستقل جدا. هیچ geometry/file/secret به localStorage منتقل نشود.

## دسترس‌پذیری و پذیرش
رابط en/ltr؛ نام فارسی پروژه bdi auto. nav نام‌دار، label ثابت، error نزدیک فیلد، status polite؛ عدم تمرکز خودکار روی اعلان. جدول scroll موضعی. 200% zoom و widths 375/768/1280/1440/1920، touch، keyboard، reduced motion باید در QA ثبت شوند. prototype تضمین WCAG نیست؛ contrast و screen reader smoke در مرحله آزمون واقعی لازم‌اند. basemap diagram fixture است و سرویس tile تأیید نشده.

## خروجی لازم پس از Gate
spec و plan featureها، TDD رفتار، قرارداد fixtures مشخص، QA frontend واقعی، archive/manifest/checksum. این prototype هیچ‌یک از اجرای backend، packaging، انتشار یا live را اثبات نمی‌کند.

## جزئیات قرارداد اجزا و wireframe
Button: props intent/disabled/reason/busy؛ busy guard مشترک shortcut. Input: id/label/value/error/description، error با aria-describedby. Dialog: title/onClose/initialFocus؛ cancel مستقل از validation. Status: domain/status/reference؛ connection هیچ terminal status جعل نکند. Layer: id/origin/visible/style/order/legend، انتخاب map/table shared feature id. Table: columns/rows/page/cursor/selection/sampleCount/total؛ unknown total متن روشن.

```
Projects: nav | search + sort + create | project list
Data: nav | search + kind + Add data | metadata rows → Inspect
Analysis: nav | project + explicit input/role | query → parameters → preview → Run
Map: nav | data/layers 240 | map + toolbar | result inspector 280
Results: nav | run context | Summary / Table / Files | advanced details
Identity: brand | focused form/state panel | recovery + membership policy links
Mobile: project header | Map / Data / Results | one scrollable active view + job status
```
افزوده prototype: identity نماهای مجزا دارد؛ search/filter داده و انتخاب raster، mapping metadata-only، layer style/visibility/order و feature selection مشترک diagram/table قابل مشاهده‌اند. Run simulation و shortcut یک guard دارند؛ هر تغییر ورودی revision را stale می‌کند. تمامی داده‌های علمی و job شبیه‌سازی‌اند.

## همسویی با تصمیم‌های قرارداد
مرجع تصمیم‌های تیم: docs/redesign-2026-12-14/decisions.fa.md و شش spec در .planning/specs. profile قدیمی بدون lifecycle معتبر، legacy-host است با capabilities جدید unknown؛ healthy به authenticated تعبیر نمی‌شود. نقش/باند/CRS که schema میزبان نمی‌پذیرد، اجرا را با دلیل متوقف می‌کند؛ payload extra ارسال نشود. History پروژه بدون binding معتبر unavailable است و account recent runs نمای جدا با label Limited account history و سقف100 دارد. URL نهایی hash است و ownership بعد refresh بررسی می‌شود؛ prototype URL نهایی نیست.
حفظ draft صرفاً در حافظه همان صفحه بدون unload است؛ full-page re-auth/refresh آن را از دست می‌دهد. prototype اکنون state error/expired را روی فرم فعلی و مقادیر حافظه بازسازی می‌کند، خطای upload کنار فایل و خطای analysis کنار plan است؛ recovery شبیه‌سازی همان tab است. این رفتار وعده حفظ draft در redirect هویت نیست. subject change/logout در محصول باید حافظه را پاک کند. preferences بدون subject پایدار persistence شخصی ندارد.

## اصلاح Gate دور سوم
guard نمونه اکنون session/profile/project/input/validation/busy و stateهای denied/unknown/expired/offline را بررسی می‌کند؛ shortcut نیز همان guard دارد و در نبود فرم هیچ submit انجام نمی‌دهد. raster hosted با نبود قرارداد band mapping مسدود است. Map موبایل کنترل صریح باز/بسته‌کردن Data and layers و Feature table and selection دارد تا visibility/style/order و انتخاب مشترک بدون نیاز به دسکتاپ قابل بررسی باشند. نوار job fixture در همه screenها باقی است؛ connection offline وضعیت سرور را شکست معرفی نمی‌کند. این نوار وضعیت fixture ثابت را نمایش می‌دهد و polling واقعی نیست.
