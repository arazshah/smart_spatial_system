# وضعیت تجمعی اجرای برنامه

تاریخ آغاز: ۲۰۲۶-۱۲-۱۸. مرجع کار: [برنامهٔ اصلی](../../superpowers/plans/2026-12-15-backend-spatial-intelligence-completion.fa.md)، [مشخصات پذیرش](../../superpowers/specs/2026-12-15-backend-spatial-intelligence-completion.fa.md)، [نقشهٔ اجرا](../../superpowers/plans/2026-12-18-backend-spatial-intelligence-execution.fa.md).

| فاز | وضعیت | وظایف |
|---|---|---|
| M0 | **تکمیل و تأییدشده**؛ [گزارش](M0-report.fa.md) | A01–A02 انجام شد |
| M1 | **تکمیل و تأییدشده**؛ [گزارش](M1-report.fa.md) | A03–A08 و ماتریس پوشش قابلیت‌ها انجام شد |
| M2 | **تکمیل و تأییدشده**؛ [گزارش](M2-progress.fa.md) | B01–B07 |
| M3 | **تکمیل و تأییدشده**؛ [گزارش](M3-progress.fa.md) | C01–C06 |
| M4 | باز | D01–D09 |
| M5 | باز | E01–E04 |
| M6 | باز | E05–E07 |

**شواهد M0:** commitهای `0cc00fa` و `f6d1107`؛ ۱۲۰ سناریوی نسخه‌دار؛ چهار مسیر روی ۶۰ سناریوی توسعه؛ سه مسیر آفلاین روی ۱۲۰ سناریو؛ ۴۰ holdout بدون اجرای LLM؛ suite نهایی ۲۸۱۵ passed و ۸ skipped؛ `ruff check .` پاس؛ Gate 3.5=`ACCEPT` و بازبینی امنیت=`APPROVED`. محدودیت‌ها و شکاف‌های کیفیت در گزارش M0 ثبت شده‌اند.

**شواهد M1:** ۷۰ آزمون متمرکز و ۲۸۵۲ آزمون سراسری پاس، ۸ مورد skipped، ۱۰ warning؛ `ruff check .` پاس؛ Gate 3.5=`ACCEPT` و امنیت=`APPROVED`. registry واقعی: ۶۴ ماژول، ۶۴ پلاگین، ۱۰۲ قابلیت؛ گواهی معنایی فقط برای دامنهٔ اوراکل‌های M1 معتبر است.

**شواهد M2:** commit `64064b1`؛ ۲۸۹۷ passed، ۸ skipped؛ Ruff و بازبینی‌های correctness/security پاس؛ جزئیات محدودیت‌ها در گزارش M2 است.

**شواهد M3:** commit این فاز در وضعیت جاری؛ ۲۹۱۶ passed، ۸ skipped؛ Ruff و بازبینی correctness/security پاس. محدودیت‌ها در گزارش M3 ثبت شده‌اند.

**گام بعد:** M4 با D01–D09 برای worker/queue، ذخیره و بازیابی، دسترسی، بودجه و پایش.
