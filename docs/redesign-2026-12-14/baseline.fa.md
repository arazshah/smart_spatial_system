# خط مبنا — ۲۰۲۶-۱۲-۱۴

## منشأ و روش
مخزن upstream در آغاز پاک بود؛ HEAD `f76faf99133c50e51c688c1bb8dbc7590b5f5a1d`، شاخه اولیه `codex/host-integration-0.8.0`، نسخه frontend/core برابر 0.8.0 و قرارداد منتشرشده 1.0.0. شاخه کار این مأموریت `codex/frontend-redesign-2026-12-14` است. هیچ فایل S3Geo تغییر نکرده است. دستور اجرایی 247 خط، گزارش ممیزی 223 خط و شرح کار مکمل 144 خط خوانده شدند. مرجع قواعد مخزن CLAUDE.md و دستورهای AGENTS ارائه‌شده توسط کاربر است؛ فایل AGENTS.md در ریشه/والدهای این مخزن یافت نشد.

قالب‌های واقعی Spartan در `/home/araz/.claude/commands/spartan/{epic,spec,ux,plan,build}.md` وجود دارند. این‌ها دستورالعمل prompt هستند، binary اجرایی نیستند؛ مراحل epic/spec/ux از آن‌ها پیروی می‌کنند، ادعای اجرای CLI خیالی نداریم. فایل‌های `.planning/` در همین workflow ساخته شدند.

## بررسی کد
- entry: frontend/src/main.jsx → App.jsx؛ React19/Vite/Leaflet، بدون router library.
- styles.css و App.css هم‌زمان وارد می‌شوند؛ RTL و cascade قدیمی مشکل دارند. index.css فایل template است و در entry فعال import نمی‌شود؛ رنگ‌های آن مبنای برند نیستند.
- App.jsx: inferBandMapFromQuery برای NDVI/vegetation red=1/nir=2 می‌سازد؛ buildSmartPayload از findBestUploadForActiveProject استفاده می‌کند و input_selection_mode=auto_project_data دارد.
- WorkbenchDrawer history fallback به safeRequests وقتی matched خالی است؛ scoped history باید جایگزین شود.
- transport مشترک cookies/CSRF، redirect:error، ممنوعیت X-API-Key، محدودیت artifact path و Blob64MiB دارد؛ این کنترل‌ها حفظ شوند.
- package_frontend.py manifest با version/commit/contract/dirty/files checksum دارد اما entry inventory صریح ندارد. اضافه‌کردن chunk بدون ارتقای مصرف‌کننده مجاز نیست.

این یافته‌ها بررسی کد هستند، تأیید رفتار authenticated live نیستند. هیچ upload/query واقعی production انجام نشد.

## آزمون‌های موجود پیش از تغییر محصول
محیط Node v24.20.0، npm9.2.0؛ vite نصب‌شده و lock هر دو 8.4.2 (package range ^8.0.12). از node_modules موجود استفاده شد؛ npm ci در این مرحله اجرا نشده است.

| فرمان در frontend | نتیجه | تفسیر |
|---|---|---|
| npm test | 7 فایل، 62 آزمون پاس | آزمون نسخه موجود |
| npm run lint | exit0؛ 0 خطا، 5 هشدار hooks | baseline warning در App/MapStage/WorkbenchDrawer |
| npm run build | exit0 | warning ineffective dynamic import client.js |
| npm run test:e2e | 4 پاس؛ desktop1280×900/mobile375×812 touch | gateway fixture، cookie/CSRF/auth expiry/download؛ نه staging |

build: CSS163.45kB (gzip30.80kB)، JS495.49kB (gzip144.76kB)، index0.45kB. اندازه‌ها گزارش Vite decimal هستند، بودجه اندازه باینری دقیق در مرحله packaging اندازه‌گیری می‌شود. هش فایل‌ها baseline است، release جدید نیست.

## بودجه عملکرد پیشنهادی برای پذیرش
همان runner و viewport و fixture با cold-cache و سه تکرار median؛ baseline runtime هنوز اندازه‌گیری نشده و عدد startup/map/table جعل نمی‌شود. در مرحله06 پیش و پس از تغییر، navigation تا اولین کنترل قابل‌استفاده، ورود fixture100/10000 feature، انتخاب feature، و تغییر صفحه جدول اندازه‌گیری شوند. هدف: عدم رگرسیون محسوس و نبود long task بیش از50ms در عملیات pagination ساده؛ هر تجاوز باید اندازه‌گیری و تصمیم مستند بگیرد. 50ms هدف مهندسی است، نتیجه آزمون نیست. اندازه gzip entry/chunks نهایی حداکثر baseline+10% به‌عنوان guard پیشنهادی؛ تغییر موجه dependency/عملکرد مستند و بازبینی شود. فایل حجیم فقط با داده کنترل‌شده و سقف حافظه، نه production.

## وضعیت
آماده‌سازی: spec/design/prototype در جریان؛ کد محصول جدید نوشته نشده. بسته جدید: ساخته نشده. انتشار عمومی: انجام نشده. استقرار live: انجام نشده. build موجود با candidate بازطراحی اشتباه نشود.
