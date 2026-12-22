# ماتریس پذیرش میزبان M6

این ماتریس نصب، فعال‌سازی، انتشار و استقرار را جدا نگه می‌دارد. وضعیت `verified` فقط وقتی مجاز است که `evidence_ref` به شاهد قابل‌بازبینی اشاره کند. ردیفی که `release_target=true` دارد باید برای عبور از release gate وضعیت verified داشته باشد.

| میزبان/سطح | نصب و import | provider/storage | feature flag و kill switch | rollback | release target | وضعیت |
|---|---|---|---|---|---|---|
| محیط محلی `.venv`، Wheel v9 و containerهای موقت | wheel خارج checkout نصب و `s3geo`/provider import شدند | Jev live Policy Engine با ورودی مستقل پاس؛ ParsPack canary put/get/hash/delete پاس؛ PostGIS از مسیر S3Geo registry روی container loopback پاس | local validation؛ rollout فعال نشده | rollback عملیاتی ندارد؛ deployment نیست | خیر | verified فقط برای شواهد محلی؛ [M6-live-jev-policy-e2e.json](../../evaluation/backend-intelligence/M6-live-jev-policy-e2e.json), [M6-s3geo-wheel-v9-behavior.json](../../evaluation/backend-intelligence/M6-s3geo-wheel-v9-behavior.json) |
| میزبان production کاربر | پلتفرم/hostname مشخص نشده | secret و ACL، worker، object store و budgetهای میزبان بررسی نشده | در میزبان واقعی آزموده نشده | نسخهٔ فعال/قبلی و مالک rollback ارائه نشده | بله | blocked تا تعیین میزبان و اجرای پذیرش |

## تفسیر

- تست provider Jev فقط اتصال و قرارداد یک تصمیم را می‌سنجد؛ معیار کیفیت مدل یا auto-act نیست.
- تست ParsPack فقط دسترسی به bucket را تأیید می‌کند؛ runtime storage backend در میزبان production از آن نتیجه نمی‌شود.
- feature flag میزبان باید adaptive execution را خاموش کند و kill switch باید اثر را در میزبان هدف متوقف کند. این رفتار در production هنوز آزموده نشده است.
- مقدار فعلی host matrix از نظر مستندسازی کامل است، اما `release_targets_verified=false` می‌ماند؛ این وضعیت باید gate انتشار را باز نگه دارد.
