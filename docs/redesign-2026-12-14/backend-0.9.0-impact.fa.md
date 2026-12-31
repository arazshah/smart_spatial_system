# تطبیق بازطراحی تأییدشده با بک‌اند 0.9.0

تاریخ بررسی: ۲۰۲۶-۱۲-۱۵. مبنا: checkout فعلی `954493d`، مقایسه با `f76faf9` نسخهٔ 0.8.0. طراحی Cartographic Studio v2 با پیام «عالی دقیقا همین را پیاده سازی کن» تأیید شده است. این سند نتیجهٔ بررسی و پیشنهاد تطبیق رفتاری است؛ شاهد پیاده‌سازی فرانت یا فعال‌سازی میزبان نیست.

## یافته‌های تأییدشده در کد

- `pyproject.toml` نسخهٔ 0.9.0 دارد؛ `frontend/package.json` هنوز 0.8.0 است. diff انتشار هیچ فایل frontend ندارد. ارتقای بک‌اند به معنی تحویل UI جدید نیست.
- مسیر legacy `/query` باقی است. خانوادهٔ `/analysis-runs` فقط با `adaptive_service` و dependency مورداعتماد سرور mount می‌شود. نصب نسخه یا health عمومی وجود این قابلیت را ثابت نمی‌کند.
- POST run تنها `query`، ورودی‌های نام‌دار `inputs` و `goal` اختیاری را می‌پذیرد؛ فیلدهای اضافی ممنوع‌اند. `project_id` در این schema نیست. header مستقل `Idempotency-Key` دارد.
- API شامل detail، events با `after/limit`، result، accepted artifact، clarification و cancellation است. list/search عمومی runها و فیلتر پروژه در این router وجود ندارد؛ history پروژه همچنان وابستگی میزبان است.
- حالت‌های واقعی run: queued، running، waiting_for_input، cancel_requested و پنج حالت نهایی succeeded، partially_succeeded، failed، blocked، cancelled. planning/evaluating/repairing وضعیت عمومی مستقل این نسخه نیستند؛ UI نباید آن‌ها را به‌عنوان وضعیت سرور جعل کند.
- clarification با `question_id`، `expected_revision` و answer ارسال می‌شود. تعارض 409 نیازمند دریافت وضعیت تازه است؛ تکرار خودکار mutation مجاز نیست.
- event API فعلی عمدتاً transition/revision و claim را منتشر می‌کند؛ هر event الزاماً زمان، متن پیشرفت یا جزئیات ارزیابی مرحله ندارد. جزئیات مراحل نتیجه از `steps/trace` قابل خواندن است. timeline غنی‌تر نیازمند projection امن سرور است.
- نتیجه coverage، warnings، run_state، accepted artifacts/layers و step evidence دارد. partial_success معادل success نیست. blocked ممکن است به reconciliation یا اقدام اپراتور نیاز داشته باشد؛ دکمهٔ resume عمومی در API نیست.
- ورودی adaptive فعلاً vector FeatureCollection است. upload_ref از resolver موجود استفاده می‌کند؛ source_ref نیازمند resolver دارای ACL میزبان است. preview نمونهٔ ۱۰۰ عارضه نباید به‌جای dataset کامل ارسال شود.
- adaptive raster موجود نیست. مسیرهای raster/scientific قبلی فقط طبق قرارداد واقعی خود باقی می‌مانند؛ حدس band، CRS یا semantic role ممنوع است.
- cancellation درخواست توقف در مرز امن است، نه kill فوری plugin. وضعیت اتصال مرورگر از وضعیت اجرای سرور جداست.
- runtime mutation مربوط به plugins هنگام run فعال 409 می‌گیرد؛ UI باید علت و راه بعدی را نشان بدهد.
- download allowlist فعلی فرانت `/analysis-runs/.../artifacts/...` را قبول نمی‌کند؛ باید با تست scope/path/base و حفظ transport مشترک افزوده شود.
- در جست‌وجوی کد محلی S3Geo، wiring مربوط به adaptive_service و analysis-runs مشاهده نشد. این مشاهده دربارهٔ checkout محلی است و وضعیت live را اثبات نمی‌کند.

## تصمیم پیشنهادی برای طراحی

جهت بصری تأییدشده حفظ شود: rail سرمه‌ای، سطح سفید، action آبی، layerهای teal/amber، Manrope و Lucide محلی و نقشهٔ غالب. اصلاح اصلی معماری جریان تحلیل است: adapter مجزای legacy و adaptive با انتخاب مبتنی بر capability صریح. خطای adaptive نباید باعث ارسال خودکار همان درخواست به legacy و ایجاد اجرای دوم شود.

جریان پیشنهادی: انتخاب پروژه و داده → نام‌گذاری ورودی‌ها و توضیح هدف → ارسال idempotent → مشاهدهٔ run → پاسخ به clarification در صورت نیاز → دریافت نتیجه و coverage → نقشه، جدول و فایل‌های پذیرفته‌شده.

### تغییر نماها

1. پروژه و کاتالوگ: readiness، نوع داده، CRS و قابلیت استفاده در مسیر انتخابی؛ binding پروژه/run نیازمند قرارداد میزبان، بدون history حدسی.
2. ساخت تحلیل: هدف، ورودی‌های نام‌دار، الزام‌ها و واحد/CRS در صورت پشتیبانی. preview واقعی از validation جدا شود؛ API adaptive فعلی endpoint preview مستقل ندارد.
3. اجرای تحلیل: کارت وضعیت واقعی، revision، وقایع موجود، بخش پرسش قابل پاسخ، درخواست لغو و تمایز توقف مشاهده از لغو اجرا. درصد پیشرفت ساختگی نمایش داده نشود.
4. نتایج: Summary/Table/Files به‌همراه coverage قابل فهم، تمایز Complete/Partial/Blocked و warningها. فقط output پذیرفته‌شده وارد نقشه و دانلود شود؛ confidence مدل احتمال صحت علمی معرفی نشود.
5. تاریخچه: تفکیک adapter و شناسهٔ legacy request از adaptive run؛ بازیابی detail با ID مجاز. فهرست scoped و pagination به API واقعی میزبان وابسته است.
6. حساب و تنظیمات: نشست و policy از میزبان، پاک‌سازی داده پس از تعویض حساب، توقف polling هنگام خروج، و توضیح محدودیت ویرایش runtime حین run فعال. کلید مدل و context سرور در فرم مرورگر تعیین نشود.

## ترتیب اجرا و پذیرش

۱. به‌روزرسانی ماتریس قرارداد و specها برای دو adapter؛ قفل‌کردن fixtureهای واقعی submission/detail/events/result/clarification/cancel و schema امن projection میزبان.

۲. افزودن حالت‌های جدید به prototype v2 و Design Gate برای همین نماهای افزوده؛ تأیید قبلی ظاهر مبنا معتبر است.

۳. plan اجرایی و Gate2؛ TDD برای transport، reducer وضعیت/revision، idempotency و stale response؛ سپس اتصال shell، داده، تحلیل، نقشه، خروجی، تاریخچه و حساب.

۴. QA مرورگر: legacy سالم، adaptive filter واقعی، ابهام و پاسخ revisionدار، پاسخ 409، نتیجه جزئی، لغو و completion race، قطع شبکه/401، refresh و restart، دو scope، دانلود accepted و رد arbitrary path، raster غیرقابل‌اجرای adaptive، قفل تنظیمات؛ desktop/mobile/keyboard و accessibility.

۵. Gate3.5 و امنیت، build و archive قابل استخراج با entry/chunk/hash؛ گزارش مجزای candidate، release، integration میزبان و live.

## کار مستقل و وابستگی میزبان

upstream می‌تواند UI، adapter استاندارد، state machine، transport، تست با backend محلی opt-in و بسته‌بندی را مستقل انجام دهد. میزبان باید فعال‌سازی context خصوصی، auth/action policy، resolver دارای ACL، binding پروژه و history، capability/session projection، مسیر gateway و download sink و pin فرانت/CSP را تکمیل کند. API detail فعلی ساختار داخلی run را برمی‌گرداند؛ پیش از hosted rollout باید projection امن و حداقل فیلدهای مرورگر تثبیت شود، نه نمایش مستقیم payload/private manifest.

بستهٔ 0.9.0 یا PyPI/live در این بررسی شبکه‌ای اعتبارسنجی نشده است. تست‌های گزارش‌شده در handoff بک‌اند شواهد نویسندهٔ آن تحویل‌اند؛ در این بررسی دوباره اجرا نشده‌اند. هیچ production code یا فایل S3Geo تغییر نکرده است.
