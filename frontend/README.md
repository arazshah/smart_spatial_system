# Smart Spatial System — frontend

React + Vite workbench for the Smart Spatial System API: create projects, upload or connect data sources, ask questions in natural language, watch the plan execute, and inspect the resulting map layers, tables, reports and files on a Leaflet map.

## Run

```bash
cp .env.example .env        # VITE_API_BASE_URL, default http://127.0.0.1:8000
npm ci
npm run dev                 # http://localhost:5173
```

Start the backend first (see the [main README](../README.md)).

## Main panels

| Area | Components |
|---|---|
| Query | `TopQueryBar`, `QueryPanel`, `QueryProgressStepper`, `RealtimeProgressModal` |
| Results | `MapStage` / `MapViewer`, `ResponsePanel`, `InspectorPanel`, `OutputFilesPanel` |
| Data | `ProjectPanel`, `UploadPanel`, `UploadBrowser`, `DataSourcePreviewMap` |
| System | `PluginManagerPanel`, `PluginConfigModal`, `WeightsPanel`, `SettingsPanel`, `RequestsPanel`, `FeedbackPanel` |

The API client lives in `src/api/client.js`.

## اتصال به میزبان از نسخه 0.8.0

فرانت‌اند کامل به‌صورت archive مستقل با manifest نسخه/commit/contract و SHA256SUMS تحویل می‌شود؛ wheel پایتون شامل dist فرانت‌اند نیست. Node 24.20.0 در `.nvmrc` و workflowها pin شده است. `npm test` آزمون transport/UI و `npm run test:e2e` مرورگر desktop/mobile را اجرا می‌کند.

`VITE_API_KEY` حذف شده است؛ فقط gateway سمت سرور کلید را نگه می‌دارد. نشست cookie و header/CSRF از runtime host configuration تأمین می‌شود. [قرارداد کامل](../docs/HOST_INTEGRATION.md) و [مهاجرت 0.7.0](../docs/MIGRATION_0_7_TO_0_8.md) را بخوانید.
