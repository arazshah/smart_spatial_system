# اجرای تطبیق فرانت با بک‌اند 0.9.0

**Goal:** اجرای Cartographic Studio v2 تأییدشده با دو مسیر صریح legacy/adaptive و UI انگلیسی LTR.

**Source:** `docs/redesign-2026-12-14/backend-0.9.0-impact.fa.md`، شش spec موجود، prototype v2 و قرارداد واقعی `api/routers/analysis_runs.py`.

**Architecture:** transport مشترک برای cookie/CSRF/download؛ adapterهای مجزا؛ state machine اجرا با revision و پاسخ دیررس؛ نماهای پروژه/داده/تحلیل/نقشه/نتیجه/تاریخچه/حساب. فعال‌سازی adaptive فقط با capability صریح میزبان.

1. **قرارداد و transport:** تست قرمز برای payload صریح، ID امن، GET polling، clarification 409، cancellation، allowlist دانلود artifact؛ پیاده‌سازی کمینه و اجرای تست.
2. **state و capability:** تست قرمز برای گذار queued/running/waiting/partial/terminal، توقف polling هنگام logout، stale response و عدم retry mutation؛ پیاده‌سازی و مرور Gate2.
3. **پوسته و داده:** انتقال توکن و دارایی‌های مجاز v2 به production؛ اتصال پروژه، upload، inspect و انتخاب ورودی واقعی؛ آزمون component و مرورگر.
4. **تحلیل:** فرم هدف/ورودی/الزام، انتخاب صریح legacy/adaptive، submit idempotent، clarification و cancellation؛ تست‌های رفتار و مرورگر.
5. **نقشه و خروجی:** Leaflet با داده واقعی، layers/legend، coverage و accepted artifacts؛ تست partial/blocked و دانلود.
6. **تاریخچه/حساب/admin:** scoped history واقعی، نشست میزبان، تنظیمات و قفل runtime در run فعال؛ تست auth و جداسازی context.
7. **Gate و بسته:** بازبینی طراحی و امنیت و Gate3.5، npm test/lint/build/e2e، package/archive/hash/base/CSP، گزارش candidate/release/live جدا.

هر فاز باید Red→Green→Refactor و یک خروجی reviewable داشته باشد. هیچ fixture طراحی به نقشه یا دادهٔ production منتقل نمی‌شود.
