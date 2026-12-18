# وضعیت تجمعی اجرای برنامه

تاریخ آغاز: ۲۰۲۶-۱۲-۱۸. مرجع کار: [برنامهٔ اصلی](../../superpowers/plans/2026-12-15-backend-spatial-intelligence-completion.fa.md)، [مشخصات پذیرش](../../superpowers/specs/2026-12-15-backend-spatial-intelligence-completion.fa.md)، [نقشهٔ اجرا](../../superpowers/plans/2026-12-18-backend-spatial-intelligence-execution.fa.md).

| فاز | وضعیت | وظایف |
|---|---|---|
| M0 | **تکمیل و تأییدشده**؛ [گزارش](M0-report.fa.md) | A01–A02 انجام شد |
| M1 | باز؛ مرحلهٔ بعد | A03–A08 |
| M2 | باز | B01–B07 |
| M3 | باز | C01–C06 |
| M4 | باز | D01–D09 |
| M5 | باز | E01–E04 |
| M6 | باز | E05–E07 |

**شواهد M0:** commitهای `0cc00fa` و `f6d1107`؛ ۱۲۰ سناریوی نسخه‌دار؛ چهار مسیر روی ۶۰ سناریوی توسعه؛ سه مسیر آفلاین روی ۱۲۰ سناریو؛ ۴۰ holdout بدون اجرای LLM؛ suite نهایی ۲۸۱۵ passed و ۸ skipped؛ `ruff check .` پاس؛ Gate 3.5=`ACCEPT` و بازبینی امنیت=`APPROVED`. محدودیت‌ها و شکاف‌های کیفیت در گزارش M0 ثبت شده‌اند.

**گام بعد:** پیش از شروع M1، برنامهٔ A03–A08، آزمون‌ها، وابستگی‌ها و شرط خروج به کاربر اعلام شود. Jev برای C02/C03 و E05 نگه داشته شده و auto-act غیرفعال است.
