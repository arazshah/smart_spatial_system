# الحاق طراحی 0.10.1

مرجع اجرایی v3: [سند طراحی](../../.planning/design/screens/workbench-v3/design.fa.md)، [prototype](../../.planning/design/screens/workbench-v3/prototype.html) و [QA script](../../.planning/design/screens/workbench-v3/qa.mjs). جهت بصری تأییدشدهٔ v2 حفظ شده و صفحه‌های Analysis، Execution، Results، History و Preferences با چرخهٔ adaptive 0.10.1 گسترش یافته‌اند.

در prototype همه داده‌ها نمونه و تعامل‌ها simulation هستند. Design Gate مستقل پس از انطباق نتایج، timeline رویدادها، navigation موبایل و tokenها ACCEPT شد. QA فرانت واقعی روی دسکتاپ ۱۲۸۰ و موبایل لمسی ۳۷۵، انتخاب ورودی، clarification، partial coverage، revision، preferences، session expiry، دانلود و مسیرهای ناوبری را آزمود؛ ۶ تست مرورگر پاس شدند. Smoke آرشیو استخراج‌شده با CSP آزمایشی و مسیر `/workbench/` نیز پاس شد. گزارش security و Gate 3.5 در این مأموریت هر دو ACCEPT هستند.

محدودیت‌های انتشار میزبانی‌شده: session/policy provider reactive، CSRF enforcement، action authorization واقعی و scoped history باید در S3Geo وصل و provider-test شوند. این‌ها به‌عنوان upstream dependency ثبت شده‌اند و وضعیت live از وضعیت فرانت upstream جداست.
