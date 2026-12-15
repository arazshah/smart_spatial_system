# مهاجرت 0.8.0 به 0.9.0

نسخهٔ انتشار: 0.9.0. وضعیت انتشار از PyPI و GitHub Release قابل بررسی است؛ نصب بسته به معنی فعال‌سازی روی میزبان نیست.

```bash
python -m pip install --upgrade smart-spatial-system==0.9.0
```

- قابلیت جدید: adaptive run پایدار با GoalSpec، ارزیابی مرحله، repair محدود، coverage، artifacts و خروجی جزئی صریح.
- کتابخانه: `s3geo.analyze` افزوده شده؛ `s3geo.query` و مسیر HTTP `/query` رفتار قبلی را حفظ می‌کنند.
- API: خانوادهٔ `/analysis-runs` فقط با opt-in و trusted access dependency فعال می‌شود. صرف ارتقای wheel این مسیر را فعال نمی‌کند.
- داده: factory سرویس موجود، uploadهای خصوصی و registry فعال را بازاستفاده می‌کند. برای source_ref، resolver با ACL میزبان تزریق شود.
- مدل: decision/planning اختیاری و جدا؛ Jev بدون calibration واقعی advisory است. هیچ تماس پولی پیش‌فرض اجرا نمی‌شود.
- ذخیره: زیر runtime خصوصی، `adaptive/runs.sqlite3` و `adaptive/artifacts/` ایجاد می‌شود؛ migration مخرب storage قدیمی ندارد.
- API تغییر تنظیمات پلاگین در context دارای adaptive run فعال با 409 متوقف می‌شود؛ رفتار پیش‌فرض legacy بدون سرویس adaptive حفظ شده است.
- frontend این تغییر مسیر جدید را خودکار مصرف نمی‌کند؛ میزبان باید UI و جریان polling/clarification/cancellation را متصل کند.

برای نصب و فعال‌سازی، `docs/handoffs/s3geo-adaptive-0.9.0.fa.md` و برای قرارداد کامل `docs/ADAPTIVE_RUNS.md` را ببینید. نسخهٔ قرارداد قدیمی میزبان تغییر نکرده؛ API تطبیقی افزایشی و opt-in است. rollback به 0.8.0 باید پس از پایان/توقف runها انجام شود؛ دادهٔ adaptive را برای بازیابی نگه دارید و همزمان دو نسخه را روی یک context اجرا نکنید.
