# دارایی‌های نمونه طراحی v2

- Manrope400/600/700: فایل‌های محلی از Google Fonts، family Manrope، نسخه ارائه‌شده v23؛ مجوز OFL در MANROPE-OFL.txt. URL manifest در typography منبع Google Fonts است. هیچ font خارجی در runtime درخواست نمی‌شود.
- آیکون‌ها: lucide-static0.468.0، SVGهای اصلی از cdn.jsdelivr.net/npm/lucide-static@0.468.0/icons/ دانلود و محلی شده‌اند؛ مجوز ISC در LUCIDE-LICENSE. upload-cloud.svg نام محلی cloud-upload.svg و more-horizontal.svg نام محلی ellipsis.svg است؛ هیچ آیکون UI دست‌ساز یا emoji استفاده نشده.
- map-study.svg: تصویرسازی برداری محلی برای طراحی، با seed47 و ترکیب خیابان/آب/پارک و لایه‌های نمونه. داده OSM، نقشه معتبر جغرافیایی، tileprovider یا خروجی محاسبه نیست. نام محله‌ها صرفاً روایت نمونه Brooklyn است؛ برای ناوبری/اندازه‌گیری استفاده نشود.
- map-data.js همان SVG درون یک ثابت برای تعامل قابل‌دیدن layer visibility/opacity/labels است. کد fixture به runtime تولید منتقل نمی‌شود.

منابع شبکه فقط برای تهیه دارایی‌های مجاز استفاده شدند؛ prototype بعد بارگذاری فقط assetهای همین origin محلی را می‌خواند، API و CDN زمان اجرا ندارد. مسیر نهایی CSP/base و bundling در implementation از نو بررسی می‌شود؛ prototype قرارداد artifact منتشرشده نیست.
