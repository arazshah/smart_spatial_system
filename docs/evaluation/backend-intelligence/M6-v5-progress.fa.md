# ارزیابی E05 نسخهٔ v5 — وضعیت میان‌مرحله‌ای

## هویت و جداسازی داده

- Manifest: `tests/fixtures/backend_intelligence/m6-dev-tuning-v5.json`
- SHA-256 کل manifest: `170ac87e208c0c597ec3a37f4222a53b6772b9691f992d1a38e7c00740832ba5`
- پرامپت ساختاریافته v3 SHA-256: `25c5130ae4f63b9f6b39bfdd4cd902a1d41c2a71f404a5521880868ffa38954a`
- Development: 42 نمونه برای هر زبان؛ Calibration و Tuning هر کدام 63 برای هر زبان. v4 در هیچ tuning استفاده نشده است.
- داده‌ها synthetic/reference هستند؛ تا بازبینی مستقل کیفیت برچسب و پیش‌شرط عملیات، نتیجه را پذیرش نهایی نمی‌دانیم.

## A/B واقعی Development (خام، threshold=0)

| زبان / پرامپت | درست / n | Recall PROCEED | Precision PROCEED | FAR | Brier | ECE |
|---|---:|---:|---:|---:|---:|---:|
| فارسی legacy | 31/42 | 0.286 | 1.000 | 0/28 | 0.337 | 0.105 |
| فارسی structured | 34/42 | 0.429 | 1.000 | 0/28 | 0.248 | 0.077 |
| انگلیسی legacy | 31/42 | 0.214 | 1.000 | 0/28 | 0.316 | 0.130 |
| انگلیسی structured | 36/42 | 0.643 | 0.900 | 1/28 | 0.210 | 0.103 |

این نتیجه نشان می‌دهد metadata ساختاریافته برای فارسی/انگلیسی مفید است اما مشکل فارسی را حل نکرده و برای انگلیسی یک false acceptance داشته است. نمونه‌ها کوچک‌اند؛ بازه‌های ۹۵٪ FAR برای صفر از ۲۸ نیز به‌قدر کافی تنگ نیست. این داده برای انتخاب نهایی threshold یا ادعای Gate مناسب نیست.

## تفکیک لایه‌ها

- خام: جدول بالا.
- کالیبراسیون: split مستقل ۶۳ نمونه‌ای هر زبان؛ grid temperature فقط روی Calibration fit شد (fa 0.82، en 0.84)، isotonic یک‌به‌همه هم فقط روی Calibration fit شد.
- Tuning (n=63/زبان): raw Brier برای fa/en برابر 0.2777/0.2398؛ temperature برابر 0.2771/0.2344؛ temperature+isotonic برابر 0.0908/0.1127. Isotonic پیش از threshold به‌ترتیب ۲ و ۳ false acceptance داشت؛ Brier بهتر تضمین ایمنی نیست.
- threshold با قاعدهٔ «بیشترین تصمیم درست، FAR مشاهده‌شده صفر، سپس بیشترین coverage» فقط از Tuning انتخاب شد. Raw و temperature هر دو زبان threshold=0، FAR=0، Recall fa/en برابر 0.429/0.571 و Coverage=1 دارند. Isotonic در هیچ زبان threshold صفر-FAR نداشت؛ در threshold=1 هنوز ۲ فارسی و ۱ انگلیسی false acceptance ماند و `no_zero_fa_threshold` ثبت شد. هیچ روش بر اساس Holdout انتخاب نشده است.
- Backend Policy Engine: خروجی provider مساوی تصمیم اجرای سیستم نیست. تست قطعی موجود `tests/test_next_action_policy.py::test_model_cannot_authorize_proceed_or_partial_for_unassessed_operation` اثبات می‌کند مدل نمی‌تواند مجوز بسازد، ولی سنجش E2E با artifact واقعی و adjudication در گزارش provider-only هنوز انجام نشده است.

## هزینه

Ledger پایدار در پوشهٔ cache کاربر نگهداری می‌شود؛ مسیر محلی ثبت عمومی نمی‌شود. سقف یک دلار شامل prior ثبت‌شدهٔ `$0.024752911` است. پس از Calibration، exposure کل upper-bound `$0.031819609` گزارش شد. درخواست‌های جدید فقط از همین ledger استفاده می‌کنند.

## Gate

**E05: باز / Passed نیست.** Holdout v4 تاریخی و دست‌نخورده باقی مانده. تا ارزیابی مستقل جدید با معیارهای منجمد، هزینهٔ نهایی، calibration/tuning و اثبات policy E2E، Auto-act خاموش است.
