# گزارش نهایی M3 — چرخهٔ تصمیم، گفت‌وگو و پاسخ

تاریخ اجرا و gate: ۲۰۲۶-۱۲-۱۹. **وضعیت: تکمیل؛ Gate 3.5=ACCEPT؛ امنیت=APPROVED.**

## دامنه و مبنا

- برنامهٔ اجرایی: [بستهٔ C](../../superpowers/plans/backend-intelligence/c-reasoning-dialogue.fa.md)
- مرجع الزام‌ها: [مشخصات جامع](../../superpowers/specs/2026-12-15-backend-spatial-intelligence-completion.fa.md)، [برنامهٔ مادر](../../superpowers/plans/2026-12-15-backend-spatial-intelligence-completion.fa.md)، [نقشهٔ اجرا](../../superpowers/plans/2026-12-18-backend-spatial-intelligence-execution.fa.md)
- پیش‌نیازهای M0–M2 تأییدشده؛ M2 در commit `64064b1` بسته شده است.
- تغییرهای همزمان frontend و redesign خارج از commit این فاز ماندند.

## خروجی C01–C06

| Task | وضعیت | پیاده‌سازی/معیار بسته‌شده |
|---|---|---|
| C01 — بستهٔ شواهد | تکمیل | `EvidencePacket` immutable شامل facts، unknowns، issue، metrics، requirement refs و revisionها؛ facts هر assessment با observation/step همراه است. projection مدل فقط فیلد و metric allowlist‌شده را می‌فرستد و موارد نامجاز را از projection حذف می‌کند. |
| C02 — سیاست اقدام بعدی | تکمیل | قواعد hard failure قبل از مدل؛ تصمیم قطعی با evidence و revision ثبت می‌شود؛ `ASK_USER` پرسش می‌سازد، `PARTIAL` فقط با policy مجاز می‌شود؛ پیشنهاد Jev محدود و مشورتی است. |
| C03 — سنجش پیشرفت اصلاح | تکمیل | issue تکراری پس از patch و بدون پیشرفت، run را متوقف می‌کند؛ شکست اول فرصت repair دارد؛ چرخهٔ plan hash و سقف patch نیز اعمال می‌شوند. |
| C04 — پرسش/پاسخ ساختاریافته | تکمیل | پاسخ slot به requirement و binding صریح operation/parameter وصل می‌شود؛ نوع داده و revision بررسی می‌شود؛ اگر binding یکتا/قابل‌اعمال نباشد پاسخ رد می‌شود. goal، clarification، plan revision و invalidation در یک commit ثبت می‌شوند. |
| C05 — پاسخ مستند | تکمیل | شمار ویژگی از artifact پذیرفته‌شده استخراج می‌شود و claim به artifact و assessment پذیرفته‌شده ارجاع می‌دهد؛ unknownهای coverage منتشر می‌شوند؛ claim فاقد assessment رد می‌شود. |
| C06 — حافظهٔ محدود | تکمیل | SQLite با scope معتبر، TTL سی‌روزه، opt-out، حذف و allowlist ترجیحات؛ API فقط با conversation ID صریح حافظه را به context تصمیم وصل می‌کند. |

## شواهد gate

- آزمون‌های متمرکز C01–C06 و integrationهای adaptive/API: **۴۱ passed** در آخرین اجرای متمرکز.
- کل suite پس از آخرین تغییرها: `.venv/bin/python -m pytest -q` → **۲۹۱۶ passed، ۸ skipped، ۱۰ warnings in 127.92s**.
- lint: `.venv/bin/ruff check .` → **All checks passed**.
- whitespace: `git diff --check` → پاس.
- بازبینی مستقل correctness: **Gate 3.5=ACCEPT**.
- بازبینی مستقل امنیت: **APPROVED**؛ با قید اجرایی اینکه حافظه فقط با conversation ID صریح مصرف شود، و همین رفتار در controller پیاده شده است.

## محدودیت‌ها

1. حافظه فقط سه ترجیح محدود را می‌پذیرد و در نبود conversation ID استفاده نمی‌شود؛ ذخیرهٔ متن گفتگو یا دادهٔ تحلیلی در حافظهٔ ترجیحات مجاز نیست.
2. اتصال slot به plan نیازمند `slot_bindings` صریح در requirement است؛ binding ناموجود/مبهم به اصلاح plan نیاز دارد و مقدار حدسی اعمال نمی‌شود.
3. پیشنهاد مدل خودبه‌خود اقدام اجرایی نمی‌شود؛ eligibility قطعی، بودجه، نسخهٔ شاهد و calibration همچنان لازم‌اند. auto-act بدون calibration معتبر فعال نیست.
4. claimهای عمومی عددی فعلاً به شمار ویژگی vector محدودند؛ ادعاهای علمی/آماری دیگر تا اتصال producer و assessment متناظر ارائه نمی‌شوند.

## تصمیم gate و مرحلهٔ بعد

**M3 با محدودیت‌های بالا تکمیل و gate بسته شد.** پوشش C01–C06، آزمون‌های منفی/integration، suite کامل، lint و هر دو بازبینی مستقل پاس شدند. مرحلهٔ بعد طبق برنامهٔ مادر **M4 — اجرای پایدار و عملیات (D01–D09)** است.
