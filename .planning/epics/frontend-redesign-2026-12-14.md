# Epic: بازطراحی جامع فرانت Smart Spatial System

**Created**: 2026-12-14
**Status**: planning / design؛ production implementation آغاز نشده
**Owner**: تیم پروژه

## چرا
کاربر دامنه ممیزی را تأیید کرده است. هدف مسیر قابل‌اعتماد ورود → پروژه → داده → تحلیل → نتیجه و بازیابی اجرای پیشین است؛ طراحی تزئینی کافی نیست.
دستور اجرایی: `/home/araz/Projects/Career/s3geo/docs/handoffs/frontend-redesign-2026-12-14/smart-spatial-system-prompt.fa.md` و دو سند ممیزی/مکمل آن کامل خوانده شدند. دامنه تأییدشده جای تأیید طراحی هنوز نوشته‌نشده را نمی‌گیرد.

## معیارهای پایان
- [ ] همه مسیرها با API واقعی و حالت empty/loading/error/denied/unknown؛ UI انگلیسی LTR با حفظ داده فارسی.
- [ ] ورودی علمی صریح، job قابل پیگیری و history scoped؛ هیچ موفقیت یا عدد اختراعی.
- [ ] prototype و design بازبینی‌شده؛ spec/plan و Gateهای پروژه.
- [ ] تست رفتار/قرارداد/مرورگر و archive با manifest/checksum و prefix میزبان.
- [ ] dependencies میزبان و آماده‌سازی/انتشار/live جدا؛ انتشار و deploy انجام‌شده ادعا نشود.

## ترتیب featureها
| # | Feature | Status | Spec | Plan | Depends on |
|---|---|---|---|---|---|
| 1 | قرارداد، پوسته و نشست | spec draft | [spec](../specs/01-contract-shell-session.md) | پس از Design Gate | — |
| 2 | پروژه‌ها و چرخه داده | spec draft | [spec](../specs/02-projects-data.md) | پس از Design Gate | 01 |
| 3 | درخواست علمی و اجرای قابل‌پیگیری | spec draft | [spec](../specs/03-analysis-jobs.md) | پس از Design Gate | 01،02 |
| 4 | نقشه، نتایج و تاریخچه | spec draft | [spec](../specs/04-map-results-history.md) | پس از Design Gate | 01،02،03 |
| 5 | حساب، ترجیحات و قابلیت‌ها | spec draft | [spec](../specs/05-account-diagnostics.md) | پس از Design Gate | 01 |
| 6 | پذیرش، عملکرد و بسته‌بندی | spec draft | [spec](../specs/06-qa-packaging.md) | پس از Design Gate | 01،02،03،04،05 |

## brief و ریسک
۱ قرارداد و پوسته پیش‌نیاز همه؛ ۲ پروژه و داده پیش‌نیاز ورودی؛ ۳ علم و jobs ریسک نتیجه غلط/duplicate را رفع می‌کند؛ ۴ map/results/history به run معتبر وابسته است؛ ۵ حساب به قرارداد session وابسته و مستقل از جزئیات نقشه است؛ ۶ پذیرش و packaging پس از رفتارها انجام می‌شود.
میزبان schema علمی کامل، history scoped، cancel، session/capabilities و manifest shell را باید تکمیل کند. مستقل‌های upstream متوقف نمی‌شوند؛ UI وابسته حالت صادقانه می‌گیرد. خطر artifact/chunks، پاسخ دیررس و memory upload/download در پذیرش پوشش داده می‌شوند.

## Gateها
Gate 1 بررسی کامل‌بودن spec؛ Design Gate designer + critic و تأیید طراحی کاربر؛ سپس plan/Gate2 و build مرحله‌ای با TDD؛ Gate3.5 و امنیت؛ QA/package. تأیید دامنه موجود است، auto mode فعال نشده است.
