# ماتریس قرارداد میزبان 1.0.0

این موجودی از کد همین نسخه تولید شده است. جزئیات payload و رفتار در [تعریف schemaها](HOST_API_SCHEMAS.md) و [OpenAPI](contracts/host-v1/openapi.json) آمده است. object آزاد در OpenAPI به معنی schema بسته یا validation کامل نیست.

همه عملیات روی همان درخواست HTTP پاسخ می‌دهند؛ job queue، progress endpoint، SSE/WebSocket و cancel محاسبه سمت سرور **وجود ندارند**. async بودن upload handler به معنی API job نیست. Abort انتقال، لغو محاسبه را تضمین نمی‌کند.

## تمام عملیات API

| Method | Path | Wrapper | خروجی | وابستگی اختیاری |
|---|---|---|---|---|
| GET | `/` | wrapper ندارد | JSON؛ schema در snapshot | base install |
| GET | `/health` | getHealth | JSON؛ schema در snapshot | base install |
| GET | `/projects` | listProjects | JSON؛ schema در snapshot | base install |
| POST | `/projects` | createProject | JSON؛ schema در snapshot | base install |
| GET | `/projects/{project_id}` | getProject | JSON؛ schema در snapshot | base install |
| GET | `/projects/{project_id}/data-sources` | listProjectDataSources | JSON؛ schema در snapshot | base install |
| POST | `/uploads/raster` | uploadRaster | JSON؛ schema در snapshot | base install |
| POST | `/uploads/vector` | uploadVector | JSON؛ schema در snapshot | base install |
| GET | `/uploads` | listUploads | JSON؛ schema در snapshot | base install |
| GET | `/uploads/{upload_id}` | wrapper ندارد | JSON؛ schema در snapshot | base install |
| GET | `/uploads/{upload_id}/file` | downloadUpload | binary attachment | base install |
| GET | `/data-sources/{upload_id}` | getDataSource | JSON؛ schema در snapshot | base install |
| DELETE | `/data-sources/{upload_id}` | deleteDataSource | JSON؛ schema در snapshot | base install |
| PATCH | `/data-sources/{upload_id}` | updateDataSource | JSON؛ schema در snapshot | base install |
| GET | `/data-sources/{upload_id}/preview` | previewDataSource | JSON؛ schema در snapshot | base install |
| POST | `/data-sources/csv-table` | registerCSVTableSource | JSON؛ schema در snapshot | base install |
| POST | `/data-sources/wms` | registerWMSSource | JSON؛ schema در snapshot | base install |
| GET | `/connectors` | listConnectors | JSON؛ schema در snapshot | connector-dependent network/database policy + server profiles |
| POST | `/connectors/preview` | wrapper ندارد | JSON؛ schema در snapshot | connector-dependent network/database policy + server profiles |
| POST | `/data-sources/connect` | wrapper ندارد | JSON؛ schema در snapshot | connector-dependent network/database policy + server profiles |
| POST | `/data-sources/postgis` | registerPostGISSource | JSON؛ schema در snapshot | postgis; reachable PostGIS + server profile |
| POST | `/data-sources/wfs` | registerWFSSource | JSON؛ schema در snapshot | connector-dependent network/database policy + server profiles |
| POST | `/data-sources/url` | registerURLSource | JSON؛ schema در snapshot | connector-dependent network/database policy + server profiles |
| GET | `/plugins` | listPlugins | JSON؛ schema در snapshot | base install |
| GET | `/plugins/{plugin_id}` | getPlugin | JSON؛ schema در snapshot | base install |
| PATCH | `/plugins/{plugin_id}` | updatePluginState | JSON؛ schema در snapshot | base install |
| GET | `/plugins/{plugin_id}/config` | getPluginConfig | JSON؛ schema در snapshot | base install |
| PUT | `/plugins/{plugin_id}/config` | updatePluginConfig | JSON؛ schema در snapshot | base install |
| GET | `/settings/runtime` | getRuntimeSettings | JSON؛ schema در snapshot | base install |
| POST | `/settings/llm/smoke-test` | wrapper ندارد | JSON؛ schema در snapshot | configured LLM provider/network |
| GET | `/requests` | listRequests | JSON؛ schema در snapshot | base install |
| GET | `/requests/{request_id}` | getRequest | JSON؛ schema در snapshot | base install |
| GET | `/requests/{request_id}/map-layers` | getMapLayers | JSON؛ schema در snapshot | base install |
| GET | `/requests/{request_id}/outputs` | getOutputManifest | JSON؛ schema در snapshot | base install |
| POST | `/requests/{request_id}/outputs/save` | wrapper ندارد | JSON؛ schema در snapshot | base install |
| GET | `/requests/{request_id}/outputs/files` | listOutputFiles | JSON؛ schema در snapshot | base install |
| GET | `/requests/{request_id}/outputs/files/{filename}` | downloadOutputFile | binary attachment | base install |
| GET | `/requests/{request_id}/documents/{filename}` | downloadDocument | binary attachment | base install |
| GET | `/weights` | getWeights | JSON؛ schema در snapshot | base install |
| POST | `/weights/save` | saveWeights | JSON؛ schema در snapshot | base install |
| POST | `/weights/reload` | reloadWeights | JSON؛ schema در snapshot | base install |
| POST | `/weights/proposals/apply` | wrapper ندارد | JSON؛ schema در snapshot | base install |
| POST | `/planner/intent` | wrapper ندارد | JSON؛ schema در snapshot | configured LLM provider/network |
| POST | `/query` | runQuery | JSON؛ schema در snapshot | capability-dependent: postgis/raster/pdf/h3/LLM/network; registry advertises unavailable plugins |
| POST | `/feedback` | submitFeedback | JSON؛ schema در snapshot | base install |

## تمام توابع exportشده client

| تابع | Method | مسیر/نقش |
|---|---|---|
| `getHealth` | GET | `/health` |
| `getRuntimeSettings` | GET | `/settings/runtime` |
| `listPlugins` | GET | `/plugins` |
| `getPlugin` | GET | `/plugins/{plugin_id}` |
| `updatePluginState` | PATCH | `/plugins/{plugin_id}` |
| `runQuery` | POST | `/query` |
| `submitFeedback` | POST | `/feedback` |
| `listRequests` | GET | `/requests` |
| `getRequest` | GET | `/requests/{request_id}` |
| `getMapLayers` | GET | `/requests/{request_id}/map-layers` |
| `getOutputManifest` | GET | `/requests/{request_id}/outputs` |
| `listOutputFiles` | GET | `/requests/{request_id}/outputs/files` |
| `getWeights` | GET | `/weights` |
| `saveWeights` | POST | `/weights/save` |
| `reloadWeights` | POST | `/weights/reload` |
| `uploadRaster` | POST | `/uploads/raster` |
| `uploadVector` | POST | `/uploads/vector` |
| `uploadFileByKind` | POST | `/uploads/{raster / vector}` |
| `listUploads` | GET | `/uploads` |
| `createProject` | POST | `/projects` |
| `listProjects` | GET | `/projects` |
| `getProject` | GET | `/projects/{project_id}` |
| `listProjectDataSources` | GET | `/projects/{project_id}/data-sources` |
| `getDataSource` | GET | `/data-sources/{upload_id}` |
| `previewDataSource` | GET | `/data-sources/{upload_id}/preview` |
| `updateDataSource` | PATCH | `/data-sources/{upload_id}` |
| `deleteDataSource` | DELETE | `/data-sources/{upload_id}` |
| `registerPostGISSource` | POST | `/data-sources/postgis` |
| `registerWFSSource` | POST | `/data-sources/wfs` |
| `registerURLSource` | POST | `/data-sources/url` |
| `listConnectors` | GET | `/connectors` |
| `registerCSVTableSource` | POST | `/data-sources/csv-table` |
| `registerWMSSource` | POST | `/data-sources/wms` |
| `getPluginConfig` | GET | `/plugins/{plugin_id}/config` |
| `updatePluginConfig` | PUT | `/plugins/{plugin_id}/config` |
| `downloadOutputFile` | GET | `/requests/{request_id}/outputs/files/{filename}` |
| `downloadDocument` | GET | `/requests/{request_id}/documents/{filename}` |
| `downloadUpload` | GET | `/uploads/{upload_id}/file` |
| `outputFileUrl` | NONE | `URL helper; no request` |
| `configureApi` | NONE | `runtime host configuration` |
| `isAuthError` | NONE | `401/403 predicate` |
| `hostAllows` | NONE | `UI policy hint` |
| `downloadArtifact` | GET | `validated output/document/upload file route` |

`API_BASE_URL` binding قابل خواندن است؛ تابع نیست. `ApiError` نوع خطا با status/path/detail است؛ پاسخ خطای upstream به‌صورت خام نمایش داده نمی‌شود. `outputFileUrl` فقط URL فاقد secret می‌سازد و مسیر دانلود UI از ArtifactLink/transport است. تمام درخواست‌های واقعی Promise هستند؛ downloadSink می‌تواند response stream را دریافت کند. سقف fallback باینری 64 MiB است.

## تمام مؤلفه‌ها و پنل‌ها

«موجود ولی mountنشده» وضعیت baseline 0.7.0 است؛ حذف نشده و در این انتشار به رابط اصلی افزوده نشده است.

| مؤلفه | وضعیت در App | ارتباط API مستقیم |
|---|---|---|
| ArtifactLink | فعال/وابستگی App | downloadArtifact |
| DataSourcePreviewMap | فعال/وابستگی App | callback/data از والد؛ App/WorkbenchDrawer |
| FeedbackPanel | موجود ولی mountنشده | submitFeedback |
| InspectorPanel | فعال/وابستگی App | API_BASE_URL, outputFileUrl |
| Layout | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| MapStage | فعال/وابستگی App | callback/data از والد؛ App/WorkbenchDrawer |
| MapViewer | موجود ولی mountنشده | getMapLayers |
| Modal | فعال/وابستگی App | callback/data از والد؛ App/WorkbenchDrawer |
| OutputFilesPanel | موجود ولی mountنشده | getOutputManifest, outputFileUrl |
| PluginConfigModal | فعال/وابستگی App | getPluginConfig, updatePluginConfig, hostAllows |
| PluginManagerPanel | فعال/وابستگی App | hostAllows, getRuntimeSettings, listPlugins, updatePluginState |
| ProjectPanel | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| ProjectSummary | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| QueryPanel | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| QueryProgressStepper | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| RealtimeProgressModal | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| RequestsPanel | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| ResponsePanel | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| SettingsPanel | فعال/وابستگی App | callback/data از والد؛ App/WorkbenchDrawer |
| Sidebar | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| TopQueryBar | فعال/وابستگی App | callback/data از والد؛ App/WorkbenchDrawer |
| UploadBrowser | موجود ولی mountنشده | callback/data از والد؛ App/WorkbenchDrawer |
| UploadPanel | موجود ولی mountنشده | uploadFileByKind |
| WeightsPanel | موجود ولی mountنشده | getWeights, reloadWeights, saveWeights, hostAllows |
| WorkbenchDrawer | فعال/وابستگی App | callback/data از والد؛ App/WorkbenchDrawer |
| WorkbenchSidebar | فعال/وابستگی App | callback/data از والد؛ App/WorkbenchDrawer |
| WorkspaceTabs | موجود ولی mountنشده | outputFileUrl |

پنج ابزار اصلی Projects، Data Sources، History، Plugins و Settings؛ Inspector شامل Summary، Layers، Outputs، Tables، Documents، Trace و Raw است. MapStage، modalهای upload/اتصال/edit/delete/preview و TopQueryBar حفظ شده‌اند. Settings برخی کارت‌های Planned دارد؛ CSV/Table و WMS ثبت metadata هستند و نباید اجرای کامل ingestion/rendering معرفی شوند. WeightsPanel و FeedbackPanel مؤلفه‌های موجود با API واقعی‌اند، ولی baseline آن‌ها را مستقیماً در App mount نمی‌کند. UI به‌تنهایی مجوز سرور نیست.
