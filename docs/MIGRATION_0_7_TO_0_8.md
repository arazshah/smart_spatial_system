# مهاجرت از 0.7.0 به 0.8.0

۱. نسخه 0.7.0 و داده/config/weights/historyهای قابل بازیابی را backup کنید. history حافظه‌ای 0.7.0 روی restart از بین می‌رود؛ اتصال request به project، رکورد کامل نیست. این انتشار مهاجرت خودکار داده انجام نمی‌دهد.

۲. تمام `VITE_API_KEY`ها را از محیط build و فایل env حذف کنید. اگر کلید قبلاً در bundle منتشر شده، آن را افشاشده فرض و سمت سرور rotate کنید. frontend جدید این متغیر را رد می‌کند؛ فرانت‌اند به cookie نشست gateway و CSRF میزبان متصل می‌شود. self-hosted نیز برای shared key از reverse proxy محلی استفاده کند؛ key در browser header/URL/localStorage جای نمی‌گیرد. API shared-key سرور و حالت توسعه بدون key در loopback حفظ شده‌اند.

۳. base پیش‌فرض frontend از localhost:8000 به same-origin تغییر کرده است. در توسعه `.env.example` برابر `/api` با Vite proxy است؛ برای gateway مسیر نسبی دقیق را در runtime تعیین کنید. تنظیم runtime پیش از mount طبق [قرارداد](HOST_INTEGRATION.md) انجام شود. مسئولیت ورود و callback 401/403 با میزبان است.

۴. برای هر context مورد اعتماد یک process/container، cwd و config/volume مستقل بسازید. runtime_dir به‌تنهایی weights، plugin state/config و خروجی‌های legacy را جدا نمی‌کند. از factory worker و مسیرهای صریح استفاده کنید؛ یک service قدیمی را بین کاربران share نکنید. sandbox و egress/DB role بیرون هسته‌اند.

۵. plugin config HTTP دیگر raw فایل خصوصی نمی‌دهد. config ناشناخته metadata-only است؛ سه schema عمومی مستند فقط فیلدهای عمومی را patch می‌کنند و secretهای سرور را حفظ می‌کنند. برای config خصوصی یا سایر pluginها اپراتور فایل سرور را ویرایش و در صورت نیاز worker را restart می‌کند. این **تغییر قرارداد breaking** برای مصرف‌کننده raw YAML در 0.7.0 است. backupهای قدیمی و خروجی/history قبلی خودکار scrub نمی‌شوند.

۶. `history_path` persistence را opt-in می‌کند. پیش‌فرض self-hosted همان حافظه است؛ factory worker آن را فعال می‌کند. رکورد کامل و feedback بعد از restart می‌ماند؛ collector و پیشنهادهای موقتی router بازسازی نمی‌شوند. وزن saved مستقل بازیابی می‌شود. چند writer process روی directory واحد پشتیبانی نمی‌شود.

۷. همه متن‌های ثابت UI انگلیسی‌اند؛ layout و همه فایل مؤلفه‌ها حفظ شده‌اند. پنل‌هایی که از قبل mount نشده بودند، ناگهان به App اضافه نشده‌اند؛ ماتریس وضعیت واقعی را ثبت می‌کند. endpoint progress/cancel واقعی اضافه نشده است. HTML خروجی به‌صورت دانلود دریافت می‌شود؛ برای فایل بالای 64 MiB sink stream میزبان لازم است.

۸. wheel جدید را خارج از checkout نصب و frontend archive **همان release** را جدا دریافت کنید. SHA256SUMS و release-manifest شامل commit/version/contract را تطبیق دهید؛ wheel به‌تنهایی تحویل UI کامل نیست. backend باید پس از نصب همان نسخه PyPI را در metadata API گزارش کند. پیش از پذیرش S3Geo، smoke اختصاصی gateway/نشست/سهمیه خود میزبان هم لازم است؛ این ریپو آن محیط را تغییر یا آزمایش نکرده است.
