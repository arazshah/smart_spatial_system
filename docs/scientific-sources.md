# منابع علمی و حدود تأیید

تاریخ بررسی: 2026-12-10. بازیابی با HTTP GET از محیط توسعه انجام شد؛ ابزار جست‌وجوی وب در این اجرا در دسترس نبود. پاسخ موفق صفحه مستندات به معنی وجود صحنه مناسب، مجوز استفاده، امکان دانلود یا پوشش محدوده کاربر نیست. اطلاعات محصول باید پیش از تحلیل با شناسنامه همان فایل تطبیق داده شود؛ هیچ نام سنجنده‌ای نگاشت باند فایل را تعیین نمی‌کند.

| منبع رسمی | نتیجه بازیابی و گزاره بررسی‌شده |
|---|---|
| [USGS NDVI](https://www.usgs.gov/landsat-missions/landsat-normalized-difference-vegetation-index) | HTTP 200؛ نسبت تفاضل NIR و قرمز به جمع آن‌ها در متن صفحه تأیید شد. |
| [USGS NDMI](https://www.usgs.gov/landsat-missions/normalized-difference-moisture-index) | HTTP 200؛ کاربرد شاخص برای محتوای آب پوشش گیاهی و استفاده از NIR/SWIR در متن تأیید شد. |
| [Copernicus Sentinel-2](https://sentiwiki.copernicus.eu/web/s2-mission) | HTTP 200؛ گروه‌های باند با تفکیک ۱۰، ۲۰ و ۶۰ متر و B11 با طول موج ۱۶۱۰ نانومتر و تفکیک ۲۰ متر تأیید شد. |
| [USGS Collection 2 SR](https://www.usgs.gov/landsat-missions/landsat-collection-2-surface-reflectance) | HTTP 200؛ وجود مستندات رسمی محصول بازتابندگی سطحی تأیید شد. |
| [USGS band designations](https://www.usgs.gov/faqs/what-are-band-designations-landsat-satellites) | HTTP 200؛ جدول باندها وجود دارد؛ سنجنده و نسل محصول باید در استفاده از جدول مشخص شود. |
| [NASA ASTER SWIR alert](https://asterweb.jpl.nasa.gov/swir-alert.asp) | HTTP 200؛ متن رسمی می‌گوید داده SWIR برداشت‌شده از آوریل 2008 قابل استفاده نیست. |
| [NASA ASTER characteristics](https://asterweb.jpl.nasa.gov/characteristics.asp) | HTTP 200؛ تفکیک زمینی گروه‌های باند ۱۵، ۳۰ و ۹۰ متر در محتوای صفحه تأیید شد. |
| [NASA EMIT mission](https://earth.jpl.nasa.gov/emit/) | HTTP 200؛ صفحه مأموریت موجود است؛ اعداد طول موج و اندازه پیکسل در محتوای بازیابی‌شده یافت نشد. |
| [NASA Earthdata EMIT L2A](https://www.earthdata.nasa.gov/data/catalog/lpcloud-emitl2arfl-001) | HTTP 403؛ مشخصات عددی محصول از این صفحه تأیید نشد. مسیر آزمایشی صفحه instrument نیز HTTP 404 داد. |

طول موج و تفکیک عددی EMIT در توصیه‌های ماشین‌خوان `null` است تا تأیید نشده تلقی نشود. محصول تجاری مشخصی برای تصویر با تفکیک مکانی بالا انتخاب نشده؛ مشخصات طیفی و مکانی آن نیز مجهول است. تفکیک مکانی بالا جای باندهای طیفی لازم را نمی‌گیرد.

بازه‌های کنترل سازگاری نقش باند در سرویس (قرمز ۶۰۰–۷۱۰، NIR برابر ۷۵۰–۱۱۰۰ و SWIR1 برابر ۱۵۰۰–۱۸۰۰ نانومتر) حدود محافظه‌کارانه مهندسی پیرامون باندهای مستند MSI/OLI هستند، نه استاندارد رسمی شناسایی سنجنده یا تضمین قابل‌مقایسه بودن پاسخ طیفی. مقدار اعلام‌نشده حدس زده نمی‌شود. شاخص طیفی نوع ماده، عیار، ذخیره یا احتمال کانه‌زایی را اثبات نمی‌کند؛ چنین استنتاجی به روش و داده اعتبارسنجی مستقل نیاز دارد.
