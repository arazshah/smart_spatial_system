# تحلیل علمی قابل ردیابی — نسخه 0.7.0

این نسخه لایهٔ امکان‌سنجی، استخراج محافظه‌کارانه نیازها و گزارش علمی را به همان QuerySpec، OP_CATALOG، DAG و CapabilityRegistry موجود اضافه می‌کند. موتور محاسباتی موازی ایجاد نشده است.

## نصب در Alizadeh

پس از انتشار موفق PyPI:

```bash
/home/araz/Projects/python/Alizadeh/.venv/bin/python -m pip install --upgrade 'smart_spatial_system[raster,pdf]==0.7.0'
```

فایل‌های geo_workflow و خروجی‌های پیشین تغییر نمی‌کنند. برای استفاده از رفتار جدید باید فراخوانی زیر را به کار برد؛ صرف ارتقای پکیج، منطق قدیمی geo_workflow را بازنویسی نمی‌کند.

```python
from s3geo import scientific_analysis

result = scientific_analysis(
    ['mamalu.tif'],
    'NDVI و NDMI را محاسبه کن؛ آمار باندها را بده؛ کانی‌ها و عیار و ذخیره و احتمال '
    'کانه‌زایی را بررسی کن؛ کمبود داده و پیشنهاد داده تکمیلی و گزارش PDF فارسی بده.',
    'runs/scientific',
    allowed_root='/home/araz/Projects/python/Alizadeh',
    pdf=True,
)
print(result['output_dir'])
```

فراخوانی خروجی تازه با UUID می‌سازد و مسیرهای ورودی را فقط می‌خواند. بیش از ۸ فایل، ۵۱۲ مگابایت برای هر فایل یا ۴ میلیون مقدار باندی برای هر تصویر پذیرفته نمی‌شود. ورودی فقط GTiff واقعی است؛ VRT با پسوند جعلی رد می‌شود. هیچ دانلود یا خریدی انجام نمی‌شود.

## شناسنامه و روش

برای محاسبه شاخص باید provenance با کلید مسیر canonical فایل (یا basename یکتا) ارائه شود. مدل RasterProvenance قرارداد کامل را تعریف می‌کند. نمونهٔ ساختاری زیر جایگزین شناسنامهٔ واقعی محصول نیست:

```python
provenance = {
    '/path/to/input.tif': {
        'sensor': 'Landsat 8', 'product': 'Collection 2 SR',
        'processing_level': 'L2', 'radiometry': 'surface_reflectance',
        'crs': 'EPSG:32639', 'grid_id': 'documented-current-grid',
        'bands': [
            {'role': 'red', 'index': 3, 'scale': 0.0000275, 'offset': -0.2, 'nodata': 0},
            {'role': 'nir', 'index': 4, 'scale': 0.0000275, 'offset': -0.2, 'nodata': 0},
        ],
        'quality': {'status': 'provided', 'cloud_shadow_mask_applied': True,
                    'source': 'documented QA preprocessing record'},
        'sources': ['original product metadata and processing record'],
    }
}
```

index اندیس یک‌مبنای فایل است، نه شماره باند سنجنده. مقادیر نمونه نباید به mamalu نسبت داده شوند. باندها باید پیشاپیش روی شبکه مشترک و ابر/سایه با ماسک داخلی یا nodata حذف شده باشند؛ این نسخه QA محصولات گوناگون را خودکار decode یا بازنمونه‌برداری نمی‌کند. صحت اسناد ارائه‌شده تضمین خودکار ندارد. wavelength معلوم ناسازگار، scale/offset مجهول، کیفیت نامستند یا CRS/shape متناقض مانع محاسبه می‌شوند.

NDVI/NDMI نسخه 1.0.0 روی بازتابندگی سطحی مستند اجرا می‌شوند. آمار توصیفی روی مقادیر ذخیره‌شده نیز قابل اجراست؛ مجموع شمارش معتبر به تعداد نمونه‌های باندی اشاره دارد. منابع و محدودیت هر روش در JSON ثبت می‌شوند. تشخیص ماده، عیار، ذخیره، احتمال عددی، روش‌های اختراعی و تحلیل دگرسانی تخصصی پشتیبانی نمی‌شوند.

## مدل زبانی و گزارش

provider اختیاری callable با ورودی messages و response_format است (برای نمونه client.complete از OpenAICompatibleLLMClient). فقط تمام clauseهای اصلی و operationهای مبنای محافظه‌کارانه پذیرفته می‌شوند؛ حداکثر دو تلاش و audit بدون متن exception ثبت می‌شود. استخراج پایه بر الگوهای محدود و محافظه‌کارانه تکیه دارد و فهم همهٔ قصدهای دلخواه زبان طبیعی را تضمین نمی‌کند؛ source_clauses و coverage_limitations برای بازبینی انسانی ثبت می‌شوند. خود provider باید timeout شبکه داشته باشد. کلید و base URL در تنظیمات محیطی پروژه می‌مانند. این نسخه مدل را برای اختراع روش یا مشاهده تصویری استفاده نمی‌کند.

report.json بخش‌های summary، methods، findings، limitations، unmet_requirements، recommended_data، references و narrative_sections دارد. اعداد فقط از خروجی DAG می‌آیند؛ هر یافته به نیاز، روش و artifact همراه SHA256 متصل است. HTML/PDF از JSON تولید می‌شوند. روایت اختیاری گزارش فقط شناسه‌های عبارت‌های تأییدشدهٔ NARRATIVE_CATALOG را می‌پذیرد، نه نثر آزاد مدل. فونت فارسی در محیط لینوکس از مسیر ثابت Vazirmatn یا DejaVu خوانده و داخل گزارش جاسازی می‌شود؛ برای محیط دیگر نصب فونت لازم است.

برای گزارش‌های قدیمی نثر را به یافتهٔ علمی تبدیل نکنید. با ورودی اصلی، query و provenance مستند اجرای تازه بگیرید؛ مسیرهای قدیمی دست‌نخورده باقی می‌مانند. اگر اصل داده در دسترس نیست، گزارش قبلی فقط سابقهٔ تأییدنشده است.

## MCP و API

assess_scientific_requirements و calculate_scientific_index از registry و OP_CATALOG عرضه می‌شوند؛ همان generic API و MCP موجود آن‌ها را می‌شناسند. اولی توصیه داده را در data_requirements برمی‌گرداند. دومی فقط raster object یا artifact handle و روش ثابت می‌گیرد؛ آرایهٔ بزرگ از MCP artifact store عبور می‌کند. سیاست فایل/شبکه، timeout و max_concurrency موجود تغییری نکرده‌اند. آزمون MCP timeout و زنجیرهٔ artifact پوشش دارد.

سرویس کامل علمی کتابخانه‌ای synchronous است؛ job/status server جدیدی ندارد. در اجرای مستقیم status.json تا پایان یا خطا ثبت می‌شود؛ توقف سخت فرایند ممکن است running باقی بگذارد. برای کار طولانی از سامانه job بیرونی استفاده کنید؛ timeout MCP تضمین لغو محاسبهٔ CPU در thread نیست. عرضهٔ ابزار MCP سطح بالای اجرای کامل و connector دریافت خودکار در این نسخه انجام نشده است.

## اعتبارسنجی واقعی

mamalu.tif بدون نسبت‌دادن سنجنده یا کالیبراسیون اجرا شد: آمار تکمیل؛ NDVI نیازمند فراداده؛ NDMI نیازمند داده/نگاشت طیفی مستند؛ کانی/عیار/ذخیره/احتمال پشتیبانی‌نشده. report.json تمام نیازها و پیشنهاد داده را حفظ می‌کند. PDF فارسی با Poppler رندر و بصری بررسی شد. آزمون مصنوعی GeoTIFF نیز شاخص با scale/offset متفاوت، nodata و ماسک قبلاً اعمال‌شده را از مسیر واقعی DAG تا بازخوانی GeoTIFF کنترل می‌کند.
