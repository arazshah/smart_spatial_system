# برنامه توسعه تحلیل علمی

روش اجرا: superpowers:subagent-driven-development؛ مشخصات در ../specs/2026-12-10-scientific-remote-sensing.md.

1. قرارداد علمی و روش‌ها: tests/test_scientific_remote_sensing.py ابتدا red؛ سپس application/services/scientific_remote_sensing.py: مدل‌های شناسنامه و نیاز، روش‌های نسخه‌دار، data_requirements، feasibility و اجرای محدود NDVI/NDMI. روش‌ها با منابع رسمی بررسی شوند.
2. گزارش: tests/test_scientific_report.py ابتدا red؛ سپس application/services/scientific_report.py: JSON validation، rendering RTL، جدول واقعی، PDF بدون دسترسی منابع خارجی. مدل تنها narrative JSON محدود می‌دهد.
3. اتصال: plugins/scientific_remote_sensing.py، plugin_modules و OP_CATALOG؛ اجرای همان سرویس از registry/DAG و MCP. آزمون integration و خطاهای policy/timeout موجود حفظ شوند.
4. اجرای واقعی در پوشه جدید runs روی mamalu؛ artifacts و manifest و گزارش، بررسی بصری PDF؛ راهنمای نصب/مهاجرت/query فارسی.
5. بازبینی مستقل معماری و امنیت، رفع یافته‌ها، آزمون مرتبط و ساخت wheel/sdist، افزایش نسخه، PR و انتشار GitHub/PyPI با workflow موجود؛ نصب و تأیید نسخه منتشرشده.

بودجه: پردازش فایل محدود، آرایه در artifact؛ مدل حق تولید فرمول یا مسیر ندارد. مجهول حدس زده نمی‌شود. Review focus: ماسک نامعلوم، metadata ساختگی، ریشه symlink، JSON معتبر با ادعای بی‌شواهد، completion بدون خروجی.
