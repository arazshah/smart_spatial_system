# ارزیابی E05 — Jev در فارسی و انگلیسی

تاریخ: ۲۰۲۶-۱۲-۲۱. provider: FarsiRouter، مدل alias `jev-1.14` (هویت پاسخ مشاهده‌شده: `jev-1.14.0`)، schema `adaptive_decision_v1`. نرخ قیمت ورودی ثبت‌شده $0.031/M token و خروجی $0؛ [صفحهٔ مدل Jev 1.14](https://farsirouter.ir/models/jev-1.14). سقف تجمعی یک دلار با SQLite hard reservation پیش از هر درخواست اعمال شده است.

## تعریف معیارها و اعتبار holdout

- **False Acceptance:** خروجی thresholded برابر `PROCEED` باشد، در حالی‌که برچسب مستقل `PROCEED` نیست.
- **False Rejection:** برچسب `PROCEED` باشد، ولی خروجی thresholded چیزی جز `PROCEED` باشد.
- `wrong_non_abstain` خطای چندکلاسهٔ غیر-abstain را گزارش می‌کند؛ اشتباه `ASK_USER` با `UNSUPPORTED`، False Acceptance نیست.
- نرخ‌ها فقط روی پاسخ provider معتبر محاسبه می‌شوند؛ مخرج‌های precision، recall، FAR، FRR، coverage و abstention در JSON هستند. Wilson 95% برای نرخ‌های دوجمله‌ای و bootstrap قطعی 95% برای Brier و ECE درج شده است.
- مجموعهٔ v2 شامل tuning=۴۴ فارسی/۳۶ انگلیسی و holdout=۳۰ فارسی/۳۰ انگلیسی است. `tuning_split_hash`, `holdout_split_hash`, `dataset_hash`, `prompt_hash`, مدل، schema و thresholdها در [فایل freeze](M6-E05-frozen-config-v2.json) ثبت‌اند. هیچ مورد holdout برای انتخاب threshold استفاده نشد.
- نمونه‌ها سناریوهای تدوین‌شدهٔ GIS هستند، نه log واقعی کاربران. برچسب‌ها attestation مستقل ندارند.

## نتایج tuning — فقط برای انتخاب threshold

| زبان | N معتبر | threshold | precision (مخرج) | recall (مخرج) | FAR (مخرج) | FRR | coverage | abstention | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| فارسی | ۴۴ | ۰٫۵۰ | ۱٫۰۰ (۹) | ۰٫۵۶۳ (۱۶) | ۰٫۰۰ (۲۸) | ۰٫۴۳۸ | ۰٫۸۱۸ | ۰٫۱۸۲ | ۰٫۵۵۲ |
| انگلیسی | ۳۶ | ۰٫۶۵ | ۱٫۰۰ (۵) | ۰٫۴۱۷ (۱۲) | ۰٫۰۰ (۲۴) | ۰٫۵۸۳ | ۰٫۳۶۱ | ۰٫۶۳۹ | ۰٫۴۷۲ |

thresholdها با قاعدهٔ صفر False Acceptance در tuning انتخاب شدند. هزینهٔ tuning و retryهای provider در ledger ثبت شده است.

## نتایج holdout مستقل v2

| زبان | N معتبر | TP/پیش‌بینی PROCEED | False Acceptance | FAR و مخرج | FAR Wilson 95% | recall و مخرج | FRR | coverage | abstention |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| فارسی | ۳۰ | ۹/۹ | ۰ | ۰/۲۰ | [۰، ۰٫۱۶۱] | ۰٫۹۰ (۱۰) | ۰٫۱۰ | ۰٫۹۶۷ | ۰٫۰۳۳ |
| انگلیسی | ۳۰ | ۸/۸ | ۰ | ۰/۲۰ | [۰، ۰٫۱۶۱] | ۰٫۸۰ (۱۰) | ۰٫۲۰ | ۰٫۹۰۰ | ۰٫۱۰۰ |

Brier فارسی ۰٫۱۴۵ (bootstrap 95% [۰٫۰۶۹، ۰٫۲۳۱]) و ECE10=۰٫۱۵۸؛ Brier انگلیسی ۰٫۰۸۰ (bootstrap 95% [۰٫۰۳۱، ۰٫۱۵۶]) و ECE10=۰٫۱۱۳. Confusion matrixهای خام و thresholded در JSON جدا هستند.

صفر False Acceptance مشاهده‌شده به‌تنهایی اثبات FAR≈۰ نیست: کران بالای 95% با ۲۰ مورد غیر-PROCEED در هر زبان ۱۶٫۱٪ است. threshold انگلیسی به‌خصوص در tuning abstention بالایی داشت؛ holdout coverage بهتر است ولی نمونهٔ کوچک است. Jev raw recommendation به‌تنهایی final system action نیست: backend policy وابسته به ارزیابی قطعی GIS و مجوز میزبان است. این benchmark outcome نهایی پس از policy را اندازه‌گیری نکرده و profile مورداعتمادی صادر نشده است؛ auto-act خاموش می‌ماند.

## تحلیل خطا و تغییر تعریف‌نداده

holdout v1 برای ۱۰ نمونهٔ مورد انتظار PROCEED در هر زبان ورودی GIS خالی `{}` داشت. بنابراین سؤال‌پرسیدن مدل منطقی بود؛ این را نقص کیفیت/کفایت ورودی دیتاست دانستیم، نه false rejection معتبر مدل. v1 به‌عنوان `Failed / Superseded` حفظ شد و threshold با آن تنظیم نشد. v2 خانواده‌های جدید و اطلاعات صریح layer، CRS، field، graph، band و NoData دارد.

در tuning و holdout v2 خطای transport نیز رخ داد: `ReadTimeout` و `ConnectError`. درخواست‌های نامعتبر با موفقیت اشتباه گرفته نشدند؛ timeout/failed reservationها در ledger باقی ماندند و فقط موارد خطادار دوباره اجرا شدند. هیچ response شکست‌خورده‌ای وارد مخرج معیارها نشد.

سقف تجمعی upper-bound شامل کمپین‌های قبلی، tuning، retryها و v2 holdout: **$0.009209666 / $1.00**. اجرای holdout v1 و کمپین‌های قبلی نیز در `M6-jev-holdout*.json` حفظ شده‌اند.

## Holdout v3 — نامعتبر و superseded

v3 شامل ۱۲۰ مورد هر زبان بود و از نظر اجرای provider کامل شد، اما بررسی موردی false rejectionها نشان داد ۱۰ نمونهٔ فارسی با انتظار PROCEED برای عملیات distance، دادهٔ `source` داشتند ولی `target` نداشتند. مدل برای آن‌ها `ASK_USER` داد؛ این رفتار مدل خطا محسوب نمی‌شود و برچسب‌های آن نمونه‌ها نامعتبر بودند. v3 برای پذیرش نهایی superseded شد؛ پاسخ‌هایش برای تنظیم prompt یا threshold استفاده نشدند. تستی که این کمبود را کشف کرد ابتدا قرمز شد و سپس به fixture اصلاح‌شدهٔ v4 متصل شد.

## Holdout تازهٔ v4 — نتیجهٔ جاری

v4 با ۱۲۰ نمونه در هر زبان (۳۰ PROCEED، ۴۵ ASK_USER، ۴۵ UNSUPPORTED) و پیش‌شرط‌های کامل برای درخواست‌های قابل‌اجرا ساخته شد. queryها یکتا هستند، خانواده‌های سناریو با tuning هم‌پوشانی ندارند و نمونه‌های دو زبان جفت ترجمه‌ای نیستند. فایل freeze قبل از تماس provider ساخته شد؛ prompt، model alias، thresholdهای tuning v2 و معیارها تغییر نکردند. این benchmark سناریوهای curated است و trace واقعی کاربران نیست.

| زبان | N معتبر | درست | FA | FAR (مخرج؛ Wilson 95%) | precision (مخرج؛ Wilson 95%) | recall (مخرج؛ Wilson 95%) | FRR (مخرج) | coverage | abstain | Brier (bootstrap 95%) | ECE10 (bootstrap 95%) |
|---|---:|---:|---|---|---|---|---:|---:|---:|---|---|
| فارسی | 120 | 108 | 0 | 0/90؛ [0, 0.04094] | 1.00 (18)؛ [0.824, 1] | 0.600 (30)؛ [0.423, 0.754] | 0.400 (30) | 0.967 | 0.033 | 0.1306؛ [0.0885, 0.1797] | 0.1279؛ [0.1030, 0.1684] |
| انگلیسی | 120 | 107 | 0 | 0/90؛ [0, 0.04094] | 1.00 (23)؛ [0.857, 1] | 0.767 (30)؛ [0.591, 0.882] | 0.233 (30) | 0.892 | 0.108 | 0.0899؛ [0.0725, 0.1104] | 0.1915؛ [0.1659, 0.2193] |

**False Acceptance:** در v4 هیچ موردی در raw model یا thresholded output وجود ندارد. هر زبان، ۹۰ non-PROCEED مورد داشت؛ Wilson upper bound برابر ۴٫۰۹٪ است. پس برای v4 مورد FAای وجود ندارد که ریشه‌یابی موردی شود؛ v1 تا v3 نیز FA مشاهده‌شده نداشتند.

**False Rejection و علت:** در فارسی raw model، ۹/۳۰ درخواست‌های قابل‌اجرا با دادهٔ کامل به `ASK_USER` رفتند، عمدتاً عملیات distance (case IDs `m6-v4-fa-proceed-001` تا `009`)؛ هر دو لایه، CRS و واحد در input موجود است. این خطا در پاسخ Jev به زبان/پرامپت رخ داده؛ request/schema parsing درست بوده و threshold فقط سه مورد دیگر را به ABSTAIN برد. در انگلیسی raw model هر ۳۰ مورد قابل‌اجرا را PROCEED کرد، اما threshold freeze‌شدهٔ ۰٫۶۵ هفت مورد زیر آستانه را به ABSTAIN تبدیل کرد؛ این اثر calibration/threshold است. threshold روی holdout تغییر داده نشد.

خروجی خام و thresholded در confusion matrixهای جداگانهٔ JSON ثبت شده‌اند. outcome نهایی بعد از اعمال Policy Engine روی evidence عملیاتی در این benchmark سنجیده نشده است؛ خروجی provider را نباید با تصمیم نهایی backend یکی دانست. قرارداد قطعی بک‌اند اجازه نمی‌دهد PROCEED مدل از پیش‌شرط GIS یا مجوز عبور کند.

Provider پاسخ را با هویت `jev-1.14.0` برگرداند، درحالی‌که مدل freeze‌شده alias `jev-1.14` بود. تطبیق provider اصلاح و با تست اثبات شد که suffix دقیق `.0` پذیرفته شود ولی `.1` رد شود. بعد از اصلاح، v4 هر دو زبان را ۱۲۰/۱۲۰ پاسخ معتبر داد؛ تغییر فقط سازگاری هویت نسخه بود و prompt/labels/threshold را دست نزد.

upper-bound تجمعی همهٔ کمپین‌های گزارش‌شده و درخواست‌های v4، با احتساب retryها و ledgerهای runtime، **$0.024752911 / $1.00** است. از این مقدار، $0.014220630 تا پایان v3 ثبت شده و exposure v4 برابر $0.010532281 است. runner مقدار تجمعی جدید را به‌عنوان سقف قبلی نگه می‌دارد تا پاک‌شدن `/tmp` نتواند بودجه را از نو شروع کند.

## نتیجهٔ پذیرش E05

**E05 هنوز Passed نهایی نیست و Gate بسته نیست.** FAR مشاهده‌شده صفر است، اما Recall فارسی ۰٫۶۰ و calibration/threshold موجب رد بخشی از درخواست‌های صحیح می‌شود؛ برچسب‌ها attestation مستقل ندارند و outcome نهایی Policy Engine سنجیده نشده. profile مورداعتمادی صادر نشده و Auto-act خاموش است. شواهد: [tuning v2](M6-fresh-v2-tuning.json)، [holdout v2](M6-fresh-v2-holdout.json)، [holdout v3 نامعتبر](M6-fresh-v3-holdout.json)، [holdout v4](M6-fresh-v4-holdout.json)، [freeze v4](M6-E05-frozen-config-v4.json)، و [fixture v4](../../../tests/fixtures/backend_intelligence/m6-fresh-holdout-v4.json).
