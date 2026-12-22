# قالب شواهد آمادگی انتشار M6

وضعیت اولیه: `not_ready` تا تکمیل evidenceهای زیر.

| شاهد | وضعیت | مرجع |
|---|---|---|
| E05 provider واقعی، tuning و holdout دست‌نخورده، هزینه و locale | باز | M6-progress.fa.md |
| E06 بار ۲۰×۵، بازیابی خرابی و منابع میزبان | محلی: persistence probe پاس؛ سایر faultها باز | M6-runtime-load.json و M6-progress.fa.md |
| نصب wheel خارج checkout و regression legacy | wheel نهایی نصب و dotted importهای S3Geo پاس؛ suite کامل ۳۰۲۱ passed | M6-runtime-evidence.json و M6-progress.fa.md |
| بازبینی مستقل correctness/security | باز | M6-progress.fa.md |
| راهنمای اپراتور و S3Geo، feature flag و rollback | سند اولیه نوشته شد؛ آزمون gate نهایی باز | operator-guide.fa.md و s3geo-integration.fa.md |

## سیاست اعلام readiness

هر artifact باید امضای Ed25519 معتبر داشته باشد. gate فقط `M6_RELEASE_ATTESTATION_PUBLIC_KEY` را می‌گیرد؛ کلید عمومی ۶۴ رقم hex است. کلید خصوصی امضا فقط نزد attestor مستقل release یا KMS مورداعتماد می‌ماند و هرگز به gate، runner عادی، مخزن، artifact، لاگ یا گزارش داده نمی‌شود. attestor فقط پس از راستی‌آزمایی اجرای فرمان‌ها، revision و شواهد خام امضا می‌کند. هر مدرک باید `release_id` و `git_revision` برابر manifest همان candidate را امضا کند. اندازهٔ هر artifact حداکثر ۵ MiB است. SHA-256 فایل فقط تمامیت فایل را می‌سنجد و جای امضای مورداعتماد را نمی‌گیرد.

تنها `verify_release_candidate` با attestation معتبر و evidence واقعی برای semantic holdout، calibration غیرمصنوعی، بار، fault recovery، wheel خارجی، legacy، security، correctness و handoff کامل می‌تواند آمادگی را اعلام کند. تولید artifact ساختگی یا صرفاً status برابر `passed` مردود است. نبود هر شاهد یا کلید مورداعتماد، وضعیت را `not_ready` نگه می‌دارد.
