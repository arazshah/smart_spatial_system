# اجرای worker یک context مورد اعتماد

این نمونه فقط هسته را راه‌اندازی می‌کند؛ login/CSRF/ACL و sandbox ایجاد نمی‌کند. supervisor میزبان context root را از هویت معتبر انتخاب می‌کند، نه tenant_id مرورگر.

```bash
python -m venv /opt/sss-venv
/opt/sss-venv/bin/pip install 'smart-spatial-system[raster,pdf]==0.8.0'
/opt/sss-venv/bin/python -c "from smart_spatial_system.host_worker import prepare_worker; prepare_worker('/srv/sss/context-a')"
cd /srv/sss/context-a
export SMART_SPATIAL_CONTEXT_ROOT=/srv/sss/context-a
export GEOCHAT_PLUGIN_CONFIG_DIR=/srv/sss/context-a/config/plugins
# Inject SMART_SPATIAL_API_KEY from the server secret manager. Never echo it.
/opt/sss-venv/bin/uvicorn smart_spatial_system.host_worker:create_worker_app --factory --host 127.0.0.1 --port 8001
```

برای context دوم root و port و volume مستقل بدهید؛ هرگز env فرایند جاری را بین requestها عوض نکنید. برای hook auth/policy میزبان یک factory کوچک بسازید و `create_worker_app(auth_dependency=..., policy_dependency=...)` را صدا بزنید؛ server key تنظیم‌شده همچنان بررسی می‌شود.

gateway روی همان origin frontend، نشست و CSRF را بررسی و header کلید سرور را فقط روی شبکه خصوصی اضافه می‌کند. هیچ کلیدی در نمونه فرانت‌اند نیست. policy باید عملیات global را برای کاربر عادی deny کند؛ schema عمومی config به معنی مجوز نوشتن نیست. برای deny مطلق قابلیت‌های خطرناک، تنظیم plugin، مسیرهای legacy، امتیاز OS، mount و egress باید با هم محدود شوند. stdout/لاگ و backupها نیز خصوصی‌اند.

فرایند مستقل فقط حافظه/env/cwd را جدا می‌کند؛ بدون sandbox هنوز می‌تواند absolute path و شبکه مجاز OS را ببیند. آزمون خودکار دو subprocess و restart در `tests/test_host_process_isolation.py` همین مرز را اثبات می‌کند و sandbox را اثبات نمی‌کند.
