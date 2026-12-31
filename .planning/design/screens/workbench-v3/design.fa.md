# Cartographic Studio v3 — جریان تطبیقی 0.10.1

تاریخ: ۲۰۲۶-۱۲-۲۸. وضعیت: prototype تکمیل و مرورگر دسکتاپ/موبایل آزموده شد؛ Design Gate مستقل در انتظار بازبین. جهت بصری پایه همان v2 تأییدشدهٔ کاربر است. این سند وضعیت‌های جدید تحلیل تطبیقی را به آن اضافه می‌کند؛ fixtureهای prototype نتیجهٔ واقعی نیستند.

## پایه برند و قرارداد

پوستهٔ سرمه‌ای `#132c45`، action آبی `#2962e8`، ink `#172e44`، secondary `#607285`، teal `#087f8c`، amber fill `#d79a2b` و سطح سفید روی `#f4f6f9` حفظ شده‌اند. Manrope 400/600/700 و آیکون‌های Lucide محلیِ قبلاً تأییدشده در prototype استفاده می‌شوند. متن UI انگلیسی و LTR است. نقشهٔ illustrative v2 تنها در نماهای قدیمی نمونه است و هیچ نتیجهٔ جغرافیایی واقعی را ادعا نمی‌کند.

مرجع canonical توکن‌ها `../../system/tokens.md` و `../../system/tokens.css` است؛ prototype آن CSS را قبل از style صفحه بارگذاری می‌کند. رنگ‌های ثانویهٔ کاربردی: nav-active `#29465e`، blue-soft `#edf3ff`، teal-soft `#e4f4f1`، amber-soft `#fff5df`، amber-text `#9a6511`، danger `#b13c43` و line `#e1e7ee`. هر shade زمینه همراه با متن/آیکون معنی‌دار است؛ amber fill برای متن کوچک استفاده نمی‌شود.

تمام رنگ‌های فعال `prototype.css` و `v3.css` اکنون از توکن‌های `tokens.css` مصرف می‌شوند. Shadeهای خاص نقشه/identity/سطح/خط/متن/سایهٔ v2 در همان فایل به‌صورت گروهی نام‌گذاری شده‌اند تا ظاهر تأییدشده بدون تغییر بماند.

اصل رفتار: وضعیت سرور، اتصال مرورگر، draft فرم و نتیجهٔ پذیرفته‌شده چهار چیز جدا هستند. هیچ درصد پیشرفت یا پوشش علمی از دادهٔ نمونه به‌عنوان حقیقت محاسبه‌شده نمایش داده نمی‌شود. نقش ورودی و شناسهٔ dataset آشکار است. قابلیت‌های hosted از میزبان می‌آیند؛ UI permission را از ظاهر صفحه نتیجه نمی‌گیرد.

## جریان کاربر

```text
Project → named vector input → goal + requirements → contract review
        → adaptive submit → observe run / answer clarification
        → terminal result → coverage + accepted output → map/table/file
```

در حالت استاندارد، همان قرارداد legacy query جدا می‌ماند. انتخاب «Standard query» در prototype تفاوت mode را نشان می‌دهد و دکمهٔ اجرای adaptive را غیرفعال می‌کند. در محصول، adapter مستقل و capability صریح انتخاب مسیر را تعیین می‌کند؛ خطا باعث fallback خودکار و اجرای دوباره نمی‌شود.

## چیدمان و وایرفریم

```text
Desktop 1280+
┌nav rail┬project header───────────────────────────────────────────────┐
│ Map    │ title + contextual stage trail                             │
│ Data   │ main task surface             │ compact evidence/contract  │
│ Analyze│ named inputs / goal           │ permission/status/next step│
│ History│ question / answer or coverage │                           │
└───────┴───────────────────────────────────────────────────────────────┘
```

نقشه در workspace اصلی v2 غالب می‌ماند. صفحات تحلیل، اجرا و نتیجه سطح‌های کاری متمرکز دارند تا فرم و شواهد خوانا باشند. در ۱۲۸۰ ستون اصلی و aside وجود دارد؛ زیر ۸۵۰، aside پس از محتوا قرار می‌گیرد؛ در ۳۷۵ stage trail افقی اسکرول می‌شود و bottom navigation v2 در دسترس است. هیچ UI حیاتی پشت hover نیست.

## نماها و اجزا

| نما | ساختار | تعامل و حالت‌ها |
|---|---|---|
| Analysis | mode picker، ورودی نام‌دار `sites`، هدف و الزام، contract review | انتخاب vector صریح؛ تأیید ورودی و review نمونه؛ CTA واحد؛ mode استاندارد CTA adaptive ندارد؛ خطا، permission unknown و draft stale در production جدا |
| Execution | status card، شناسه و revision، connection line، question card یا event timeline، goal revision aside | queued/running/waiting_for_input/cancel_requested/succeeded/partially_succeeded/blocked/failed/cancelled؛ observe و cancel عمل جدا؛ answer با revision فعلی؛ 409 به refresh نیاز دارد |
| Goal revision | درخواست تغییر، status مجوز، expected revision و توضیح QuerySpec | فقط وقتی host plan editing را اجازه دهد قابل مرور است؛ دکمهٔ submit تا QuerySpec معتبر سرور وجود نداشته باشد فعال نمی‌شود |
| Results | outcome header، coverage row، accepted output، Summary/Table/Files | Complete/Partial/Blocked صریح؛ unmet/unknown پنهان نمی‌شوند؛ فقط artifact پذیرفته‌شده لینک نقشه/دانلود می‌گیرد؛ confidence احتمال صحت نامیده نمی‌شود |
| History | mode و شناسهٔ run/request جدا، status و scope | sample برچسب‌دار؛ production فقط صفحهٔ scoped واقعی و cursor؛ pinned run به‌عنوان property نه scope مجوز |
| Preferences | display و conversation preference جدا | conversation_id scoped؛ opt out واضح؛ save تنها با capability میزبان؛ اطلاعات حساس محلی نمی‌شود |

سایر مسیرهای v2 (Map، Projects، Data، Add data، Inspect، Account، Identity و Capabilities) حفظ می‌شوند و در implementation به API واقعی وصل می‌شوند. پروتوتایپ با کنترل Design preview حالت‌های generic loading/empty/error/denied/unknown/expired را نیز نشان می‌دهد.

## وضعیت و microcopy

- `Queued`: پذیرش درخواست، بدون درصد ساختگی.
- `Running`: مرحلهٔ فعال تا زمانی که event معتبر برسد؛ timeline تنها دادهٔ event واقعی را در محصول نشان می‌دهد.
- `Input needed`: سؤال فعلی با question ID و expected revision؛ پاسخ خطا/تعارض draft را حفظ می‌کند.
- `Cancellation requested`: اعلان درخواست، نه موفقیت لغو. Stop observing فقط اتصال مرورگر را متوقف می‌کند.
- `Partial result`: output پذیرفته‌شده کنار unmet requirement. `Blocked`: بدون output یا claim موفقیت.
- `Offline`: «وضعیت اجرا نامعلوم است»؛ ارسال خودکار مجدد وجود ندارد.

## اندازه، دسترس‌پذیری و حرکت

عملیات اصلی ۱۴–۱۶px، helper ۱۱–۱۳px؛ عنوان وضعیت ۲۵–۲۹px. کنترل دسکتاپ حداقل ۴۰px و همه هدف‌های تعاملی موبایل حداقل ۴۴×۴۴px هستند. همه کنترل‌های icon-only نام دارند؛ inputها label قابل خواندن، focus ring آبی با outline offset، feedback در متن و رنگ، table اسکرول محلی و heading معنی‌دار دارند. حرکت hover/selection ۱۶۰ms و reduced motion غیرفعال می‌کند. صفحهٔ طولانی در viewport موبایل اسکرول عمودی دارد.

QA مرورگر اندازهٔ واقعی button/select/summary/checkbox label قابل‌دیدن را در ۳۷۵px می‌سنجد؛ مسیر Analysis، Execution و Results پس از اصلاح همه این کنترل‌ها حداقل ۴۴×۴۴px بودند.

## دارایی و محدودیت prototype

همه font/icon/map assetهای پوشه `assets/` از v2 تأییدشده کپی شده‌اند؛ منبع و مجوز در `assets/README.fa.md` است. asset جدید، CDN یا لینک تصویر خارجی اضافه نشده است. ابزار Gemini در این محیط Auth ندارد و scriptهای Spartan design نصب نیستند؛ ایدهٔ v3 از spec و نسخهٔ v2 مشتق شد. screenshotهای `preview-1280.png` و `preview-375.png` صرفاً evidence طراحی‌اند. `qa.mjs` تست مرورگر را تکرار می‌کند.

## handoff اجرای واقعی

`prototype.html` و `v3.js` fixture local و شبیه‌سازی را استفاده می‌کنند. React production نباید از آن‌ها به‌عنوان داده یا adapter استفاده کند. `api/routers/analysis_runs.py` نسخهٔ 0.10.1 event page با `{schema_version,events,next_cursor}` دارد؛ status/detail باید فقط public-safe projection وارد component کند. `goal-revisions` به expected_revision، requirements و query_spec معتبر نیاز دارد. Result و artifact با scope و accepted-only gate خوانده می‌شوند. قابلیت‌های network/raster وجود بک‌اندی دارند اما availability محصول از host capability و metadata معتبر می‌آید.
