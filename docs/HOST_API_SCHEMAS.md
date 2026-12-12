# schemaها و محدودیت‌های قرارداد 1.0.0

[OpenAPI snapshot](contracts/host-v1/openapi.json) schema واقعی framework برای تمام method/pathها، path parameterها، multipart و response annotation را دارد. بسیاری bodyها `dict[str, Any]` و پاسخ‌ها object آزادند؛ این انتشار آن‌ها را به schema بسته و یکپارچه تبدیل نمی‌کند. جدول زیر فیلدهای شناخته‌شده و validation کاربردی را مکمل می‌کند. فیلدهای ناشناخته ممکن است نادیده گرفته شوند؛ میزبان برای ورودی عمومی خودش validation سخت‌تر اعمال کند. `user_context` و `metadata` هویت نیستند.

| گروه/عملیات | ورودی و validation کاربردی | خروجی واقعی/فایل |
|---|---|---|
| `GET /`, `/health` | بدون body؛ public در backend | root: status/service/docs/health؛ health: status/service/plugin_modules/runtime_paths/weights/history_size و اطلاعات عملیاتی |
| `POST /query` | query:string غیرخالی، inputs:object اجباری؛ band_map:object با مقادیر قابل تبدیل به int، request_id?:string، user_context?:object، metadata?:object، min_score?:number، project_id?:string | object منعطف: status/request_id/answer، outputs، layers، metadata، warnings؛ بسته به مسیر اجرا success/artifacts/report/steps/trace/result/inspector نیز ممکن است باشند. HTTP 200 به‌تنهایی موفقیت تحلیل نیست |
| `POST /planner/intent` | query؛ LLM باید پیکربندی شده باشد | intent object؛ برنامه‌ریزی بدون اجرای plugin |
| `POST /feedback` | request_id و rating:string غیرخالی؛ rating واقعی `correct`, `partially_correct`, `incorrect`؛ issue_types?:list، expected_capability?, expected_plugin_id?, comment?, user_context?:object | request_id، feedback، signals[]، proposals[]، proposal_summary؛ برای request دارای audit_record؛ هر query از جمله status الزاماً audit ندارد |
| `GET /requests` | بدون body | list سبک `{request_id,status,answer,query}`؛ برخلاف بعضی مستندات قدیمی رکورد کامل نیست |
| `GET /requests/{id}` | request id موجود در history | رکورد کامل منعطف شامل query/inputs/production_response و audit/planning/feedback در صورت وجود؛ 404 اگر موجود نیست |
| map-layers | request موجود | object سازگار Leaflet با request_id/layers و هشدارها؛ فقط خروجی مکانی واقعاً تولیدشده |
| outputs و outputs/save | request id؛ save نیازمند رکورد زنده/بازیابی‌شده است | manifest با schema_version/request_id/directory/files؛ files شامل filename/kind/path/size_bytes/media_type؛ مسیر filesystem لینک مرورگر نیست |
| outputs/files | request id دارای manifest | list file metadata؛ manifest.json، production_response.json، audit_record.json، outputs_summary.json، map_layers.json و فایل GeoJSON در صورت تولید؛ raster/PDF تنها وقتی واقعاً ثبت/تولید شده باشد |
| outputs/files/{filename} | فایل موجود زیر directory request؛ traversal منع می‌شود | FileResponse attachment با media type حدس‌زده‌شده؛ binary/UTF-8؛ 200، Range 206/416، 404 فایل غایب |
| documents/{filename} | basename باید همان filename باشد و request_id در filename باشد؛ فقط `artifacts/reports` cwd | PDF/HTML/JSON/GeoJSON/CSV/TXT یا octet-stream attachment؛ قدیمی و محدود، endpoint عمومی برای هر مسیر دلخواه نیست |
| `POST /projects` | name غیرخالی؛ description?:string، metadata?:object | project با schema_version/project_id/name/description/created_at/updated_at/metadata/uploads[]/requests[]/outputs[]/feedback[] |
| `GET /projects`, detail, data-sources | بدون body؛ id باید موجود باشد | list پروژه، project، list داده‌های مرتبط؛ 404 شناسه ناشناخته |
| uploads/raster و uploads/vector | multipart file اجباری، kind پیش‌فرض raster/vector، project_id اختیاری | metadata upload با upload_id/filename/kind/content_type/size_bytes/path/user_context/project_id و metadata؛ backend فعلاً فایل را کامل در حافظه می‌خواند |
| `GET /uploads`, detail, file | upload id برای detail/file | list metadata، metadata، binary attachment؛ frontend wrapper برای detail upload ندارد؛ `downloadUpload` برای file موجود است |
| data-sources detail | upload id | metadata نرمال‌شده شامل source_type/name/display_name/description/tags/status/summary/connection بسته به نوع |
| data-sources PATCH | name/display_name، description، tags؛ فیلدهای پذیرفته‌شده در service | metadata به‌روزشده؛ 400 ورودی نامعتبر، 404 منبع ناشناخته |
| data-sources DELETE | upload id | نتیجه حذف فایل/metadata و جداسازی از پروژه؛ رفتار قدیمی حفظ شده؛ عمل برگشت‌ناپذیر را UI با modal تأیید می‌کند |
| data-sources preview | upload id | metadata به‌علاوه preview؛ GeoJSON FeatureCollection: feature_count، geometry_types، sample_limit=100، sample_geojson؛ raster/binary عمدتاً metadata؛ stream raster rendering نیست |
| data-sources/postgis | table غیرخالی؛ project_id?, display_name?, profile?, schema?, geom_col?, where?, limit?, output_srid?, connect_timeout? | snapshot برداری به upload ثبت می‌شود، source_type/feature_count/postgis_metadata؛ psycopg و PostGIS واقعی لازم؛ connectionهای body فقط با opt-in صریح server config و policy |
| data-sources/wfs | service یا base_url و type_name/layer؛ version?, output_format?, srs_name?, bbox?, max_features?, property_name?, timeout?, project_id?, display_name? | snapshot GeoJSON، wfs_metadata؛ network policy و سرویس WFS لازم |
| data-sources/url | url:string غیرخالی؛ profile?, timeout?, project_id?, display_name?؛ headers مرورگر رد می‌شود، kind فقط vector | GeoJSON snapshot؛ URL عمومی http(s)، redirect ممنوع، سقف size طبق plugin؛ header احراز هویت source فقط profile سرور |
| data-sources/csv-table | url یا table_name؛ display_name/name?, description?, tags?, delimiter?, encoding?, has_header?, x_column/longitude_column?, y_column/latitude_column?, crs?, geometry_mode?, project_id? | metadata-only catalog؛ ingestion کامل CSV/ساخت point layer تضمین نمی‌شود |
| data-sources/wms | base_url/url و layer_name/layers؛ project_id?, display_name/name? و گزینه‌های اتصال | metadata-only catalog؛ اجرای کامل map rendering WMS در workbench تضمین نمی‌شود |
| `GET /connectors` | بدون body | inventory connectorهای registry با capability/source_type/schema/policy/preview؛ availability به plugin و policy بستگی دارد |
| connectors/preview | capability غیرخالی، params?:object، limit:int در بازه 1..1000 پیش‌فرض20 | ConnectorResult شامل data/schema/metadata، نمونه محدود؛ **network/database operation** با مجوز data-sources.connect؛ wrapper فعلی client ندارد |
| data-sources/connect | capability یا source_type که دقیقاً یک connector را مشخص کند؛ params?:object، project_id?, display_name? | snapshot برداری ثبت‌شده؛ نوع غیرvector فعلاً برای registration رد می‌شود؛ wrapper فعلی client ندارد |
| plugins list/detail | plugin id معتبر/موجود | inventory: plugin_id/enabled/config_path/config_exists/capability_count/capabilities/skipped/skipped_error؛ registry قابلیت‌های غایب را تشخیص می‌دهد |
| plugins PATCH | enabled؛ تبدیل bool رفتار قدیمی حفظ شده | plugin inventory به‌روزشده؛ policy میزبان باید global write را منع/اجازه دهد |
| plugins config GET | plugin موجود؛ schema عمومی allowlist | plugin_id/editable/parsed/raw_yaml نمایشی/path/public_fields؛ known config شامل exists؛ unknown metadata-only؛ example_raw_yaml=null؛ secret/comment/raw فایل بازنمی‌گردد |
| plugins config PUT | دقیقاً یکی از parsed:object یا raw_yaml:string؛ فقط فیلدهای عمومی schema و type/enum مجاز | plugin_id/written/keys؛ patch public با حفظ private؛ unknown schema403، invalid400؛ backup داخلی خصوصی |
| settings/runtime | بدون body | llm/plugins/runtime/runtime_paths با projection عمومی؛ key فقط boolean configured؛ URL بدون userinfo/query/fragment و diagnostic عمومی |
| settings/llm/smoke-test | بدون body | ok/provider/model/status_code/api_key_configured/base_url sanitized؛ content_preview upstream حذف شده؛ LLM واقعی لازم؛ خطای502 عمومی؛ wrapper فعلی client ندارد |
| weights | بدون body | config/capability_weights/plugin_weights؛ فیلد وزن عددی |
| weights/save، weights/reload | بدون body | نتیجه persistence/reload و اطلاعات وزن؛ shared global mutation است مگر worker خصوصی باشد |
| weights/proposals/apply | proposal:object اجباری، save?:bool پیش‌فرض true؛ proposal نیازمند proposal_id/created_at/target/name/current_weight/proposed_weight/delta/evidence_count/signal_ids/severity_counts/signal_type_counts | approved/applied/weights/saved/saved_payload؛ عملیات مدیریتی؛ wrapper فعلی client ندارد |

خطاهای HTTP معمول: 400 validation کاربردی، 401 نشست/کلید، 403 policy، 404 شناسه/فایل ناشناخته، 422 validation framework، 502 upstream. متن خطا در UI انگلیسی و عمومی است؛ پاسخ خطا object آزاد `detail` در backend قدیمی ممکن است جزئیات بیشتری داشته باشد و gateway نباید exception داخلی را بدون بررسی عمومی کند.

پاسخ query هنوز چند شکل legacy/planning دارد؛ adapter نباید خروجی جعلی برای قابلیت غایب بسازد. dependencyهای اختیاری `postgis`، `raster`، `pdf`، `h3`، `mcp` و provider/network در inventory آمده‌اند؛ ثبت ماژول در registry به معنی آزمون سرویس خارجی واقعی نیست. `mcp` قرارداد جداگانه [MCP_SERVER.md](MCP_SERVER.md) دارد و خودکار از نشست HTTP workbench هویت نمی‌گیرد.
