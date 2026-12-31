# Cartographic Studio v2/v3 — توکن‌های مشترک

مرجع فعال پس از تأیید کاربر: `tokens.css`، `.planning/design-config.md` و `screens/workbench-v3/design.fa.md`. توکن‌های v1 مربوط به prototype ردشده بودند و دیگر مرجع اجرا نیستند. UI انگلیسی/LTR است؛ این سند فارسی برای تیم است.

| نقش | توکن | مقدار | استفاده |
|---|---|---|---|
| ناوبری | `--nav` | `#132c45` | rail و هویت workspace |
| ناوبری فعال | `--nav-active` | `#29465e` | active و hover روی زمینه سرمه‌ای |
| اقدام | `--blue` / `--blue-hover` | `#2962e8` / `#194cc6` | CTA، focus و انتخاب |
| اقدام آرام | `--blue-soft` | `#edf3ff` | selected surface و badge |
| متن اصلی | `--ink` | `#172e44` | heading و body |
| متن فرعی | `--muted` | `#607285` | راهنما و metadata |
| صفحه/سطح/خط | `--page` / `--white` / `--line` | `#f4f6f9` / `#fff` / `#e1e7ee` | ساختار کم‌نویز |
| لایهٔ teal | `--teal` / `--teal-soft` | `#087f8c` / `#e4f4f1` | لایه و satisfied state |
| لایهٔ amber | `--amber-fill` / `--amber-text` / `--amber-soft` | `#d79a2b` / `#9a6511` / `#fff5df` | لایه و unmet/attention؛ متن کوچک از amber-text |
| خطر | `--danger` / `--danger-soft` | `#b13c43` / `#fff0f0` | failure/blocked |
| آب نقشه | `--map-water` | `#d4e4eb` | فقط زمینهٔ نقشهٔ نمونه |

سایه‌های سطح و مرز نیز با نقش مشخص در `tokens.css` ثبت شده‌اند: `surface-subtle/soft/hover/selected/info/teal/teal-strong/success/warning/warning-soft` برای عمق کم و state، `line-subtle/soft/teal/blue-soft/blue/timeline/dashed` برای مرزبندی، `blue-halo/blue-halo-strong/blue-ring-soft/blue-border-soft` برای focus و انتخاب، `ink-quiet` برای متن فرعی قوی و `nav-shadow-tint` برای سایهٔ سطح. مقادیر دقیق این shadeها در CSS canonical هستند؛ مصرف‌کننده نباید hex جداگانه بسازد.

برای حفظ ظاهر تأییدشدهٔ prototype v2، تمام ۱۱۳ رنگ جزئی دیگری که در `screens/workbench-v3/prototype.css` مصرف می‌شوند نیز زیر خانوادهٔ توکن‌های `--v2-…-tone-XX` در همین CSS ثبت شده‌اند: `surface` (۴۳ shade)، `line` (۳۳)، `ink` (۱۶)، `map` (۱۰)، `identity` (۶)، `shadow` (۵). شماره‌ها شناسهٔ پایدار این نسخهٔ prototype هستند؛ در پیاده‌سازی محصول، فقط shadeهایی که واقعاً استفاده می‌شوند به توکن semantic اختصاصی component/role ارتقا پیدا می‌کنند. این گروه‌بندی اجازهٔ نگهداری ظاهر فعلی را می‌دهد و رنگ hardcoded را از stylesheet فعال حذف می‌کند.

## تایپوگرافی و اندازه

Manrope محلی با وزن‌های 400/600/700 و fallback `Segoe UI, sans-serif`. فایل و مجوز OFL در `screens/workbench-v3/assets/` است؛ production باید فونت محلی را به مسیر build خودش منتقل کند. متن عملیاتی ۱۴–۱۶px، helper ۱۱–۱۳px، عنوان صفحه ۲۴–۲۸px؛ وضعیت بزرگ حداکثر ۲۹px. فاصله‌ها ۴/۸/۱۲/۱۶/۲۴/۳۲px. radius کوچک ۶، سطح ۱۰ و dialog/شناور ۱۶px؛ سایه فقط برای سطح شناور.

کنترل معمولی دسکتاپ حداقل ۴۰px و هدف تعاملی موبایل حداقل ۴۴×۴۴px است؛ mode picker، دکمه، select، icon button و مسیرهای اصلی این معیار را دارند. focus ring آبی ۳px با فاصله ۳px است. حرکت ۱۲۰–۱۸۰ms؛ reduced-motion به حالت فوری تبدیل می‌شود. رنگ همیشه با متن یا آیکون معنی‌دار همراه است.

rail دسکتاپ ۸۰px، contextual panel نقشه ۳۱۰px، topbar ۷۶px. در موبایل rail به bottom nav تبدیل می‌شود و panel toggle دارد. نقشه فقط با دادهٔ واقعی در محصول نشان داده می‌شود؛ `map-fixture` این prototype منبع GIS معتبر نیست.
