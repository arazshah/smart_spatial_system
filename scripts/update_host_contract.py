"""Regenerate the host adapter inventory and OpenAPI snapshot from this checkout."""

from __future__ import annotations

import json
import re
from pathlib import Path

from api.main import APIConfig, create_app

ROOT = Path(__file__).resolve().parents[1]
CLIENT_ROUTES = """getHealth|GET|/health
getRuntimeSettings|GET|/settings/runtime
listPlugins|GET|/plugins
getPlugin|GET|/plugins/{plugin_id}
updatePluginState|PATCH|/plugins/{plugin_id}
runQuery|POST|/query
submitFeedback|POST|/feedback
listRequests|GET|/requests
getRequest|GET|/requests/{request_id}
getMapLayers|GET|/requests/{request_id}/map-layers
getOutputManifest|GET|/requests/{request_id}/outputs
listOutputFiles|GET|/requests/{request_id}/outputs/files
getWeights|GET|/weights
saveWeights|POST|/weights/save
reloadWeights|POST|/weights/reload
uploadRaster|POST|/uploads/raster
uploadVector|POST|/uploads/vector
uploadFileByKind|POST|/uploads/{raster|vector}
listUploads|GET|/uploads
createProject|POST|/projects
listProjects|GET|/projects
getProject|GET|/projects/{project_id}
listProjectDataSources|GET|/projects/{project_id}/data-sources
getDataSource|GET|/data-sources/{upload_id}
previewDataSource|GET|/data-sources/{upload_id}/preview
updateDataSource|PATCH|/data-sources/{upload_id}
deleteDataSource|DELETE|/data-sources/{upload_id}
registerPostGISSource|POST|/data-sources/postgis
registerWFSSource|POST|/data-sources/wfs
registerURLSource|POST|/data-sources/url
listConnectors|GET|/connectors
registerCSVTableSource|POST|/data-sources/csv-table
registerWMSSource|POST|/data-sources/wms
getPluginConfig|GET|/plugins/{plugin_id}/config
updatePluginConfig|PUT|/plugins/{plugin_id}/config
downloadOutputFile|GET|/requests/{request_id}/outputs/files/{filename}
downloadDocument|GET|/requests/{request_id}/documents/{filename}
downloadUpload|GET|/uploads/{upload_id}/file
outputFileUrl|NONE|URL helper; no request
configureApi|NONE|runtime host configuration
isAuthError|NONE|401/403 predicate
hostAllows|NONE|UI policy hint
downloadArtifact|GET|validated output/document/upload file route"""


def dependencies(path):
    if "postgis" in path:
        return ["postgis", "reachable PostGIS + server profile"]
    if path == "/planner/intent" or path == "/settings/llm/smoke-test":
        return ["configured LLM provider/network"]
    if path == "/query":
        return [
            "capability-dependent: postgis/raster/pdf/h3/LLM/network; registry advertises unavailable plugins"
        ]
    if (
        "wfs" in path
        or path.endswith("/url")
        or path.startswith("/connectors")
        or path.endswith("/connect")
    ):
        return ["connector-dependent network/database policy + server profiles"]
    return []


def main():
    import tomllib

    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    schema = create_app(api_config=APIConfig(version=version, api_key=None)).openapi()
    client = [
        dict(zip(["function", "method", "path"], line.split("|", 2)))
        for line in CLIENT_ROUTES.splitlines()
    ]
    api = []
    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            if method not in ("get", "post", "patch", "put", "delete"):
                continue
            binary = path.endswith("/file") or path.endswith("/{filename}")
            api.append(
                {
                    "method": method.upper(),
                    "path": path,
                    "schema": operation.get("requestBody")
                    or {"parameters": operation.get("parameters", [])},
                    "output": "binary attachment; Content-Type from extension; Range 206/416"
                    if binary
                    else operation.get("responses", {}),
                    "execution": "HTTP request completes with result; no background-job API",
                    "progress": False,
                    "cancel": False,
                    "dependencies": dependencies(path),
                    "public": path in ("/", "/health"),
                }
            )
    mounted = set()

    def visit(path):
        if path in mounted or not path.is_file():
            return
        mounted.add(path)
        for relative in re.findall(r'from\s+["\'](\.[^"\']+)["\']', path.read_text()):
            target = (path.parent / relative).resolve()
            if not target.suffix:
                target = target.with_suffix(".jsx")
            visit(target)

    visit(ROOT / "frontend/src/App.jsx")
    panels = []
    for path in sorted((ROOT / "frontend/src/components").glob("*.jsx")):
        if path.name.endswith(".test.jsx"):
            continue
        calls = []
        for imports in re.findall(
            r'import\s*\{([^}]+)\}\s*from\s*["\'][^"\']*api/client["\']', path.read_text(), re.S
        ):
            calls.extend([name.strip() for name in imports.split(",") if name.strip()])
        panels.append(
            {
                "component": path.stem,
                "mounted_from_App": path.resolve() in mounted,
                "client_functions": calls,
                "note": "callbacks/data from App or parent; see parent API calls"
                if not calls
                else "direct client imports",
            }
        )
    directory = ROOT / "docs/contracts/host-v1"
    directory.mkdir(parents=True, exist_ok=True)
    inventory = {
        "contract_version": "1.0.0",
        "package_version": version,
        "api": api,
        "client": client,
        "panels": panels,
    }
    for filename, data in [("openapi.json", schema), ("inventory.json", inventory)]:
        (directory / filename).write_text(
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        )
    lines = [
        "# ماتریس قرارداد میزبان 1.0.0",
        "",
        "این موجودی از کد همین نسخه تولید شده است. جزئیات payload و رفتار در [تعریف schemaها](HOST_API_SCHEMAS.md) و [OpenAPI](contracts/host-v1/openapi.json) آمده است. object آزاد در OpenAPI به معنی schema بسته یا validation کامل نیست.",
        "",
        "همه عملیات روی همان درخواست HTTP پاسخ می‌دهند؛ job queue، progress endpoint، SSE/WebSocket و cancel محاسبه سمت سرور **وجود ندارند**. async بودن upload handler به معنی API job نیست. Abort انتقال، لغو محاسبه را تضمین نمی‌کند.",
        "",
        "## تمام عملیات API",
        "",
        "| Method | Path | Wrapper | خروجی | وابستگی اختیاری |",
        "|---|---|---|---|---|",
    ]
    for row in api:
        wrappers = (
            ", ".join(
                c["function"]
                for c in client
                if c["path"] == row["path"] and c["method"] == row["method"]
            )
            or "wrapper ندارد"
        )
        output = (
            "binary attachment" if isinstance(row["output"], str) else "JSON؛ schema در snapshot"
        )
        lines.append(
            f"| {row['method']} | `{row['path']}` | {wrappers} | {output} | {'; '.join(row['dependencies']) or 'base install'} |"
        )
    lines += [
        "",
        "## تمام توابع exportشده client",
        "",
        "| تابع | Method | مسیر/نقش |",
        "|---|---|---|",
    ]
    for row in client:
        path = row["path"].replace("|", " / ")
        lines.append(f"| `{row['function']}` | {row['method']} | `{path}` |")
    lines += [
        "",
        "`API_BASE_URL` binding قابل خواندن است؛ تابع نیست. `ApiError` نوع خطا با status/path/detail است؛ پاسخ خطای upstream به‌صورت خام نمایش داده نمی‌شود. `outputFileUrl` فقط URL فاقد secret می‌سازد و مسیر دانلود UI از ArtifactLink/transport است. تمام درخواست‌های واقعی Promise هستند؛ downloadSink می‌تواند response stream را دریافت کند. سقف fallback باینری 64 MiB است.",
        "",
        "## تمام مؤلفه‌ها و پنل‌ها",
        "",
        "«موجود ولی mountنشده» وضعیت baseline 0.7.0 است؛ حذف نشده و در این انتشار به رابط اصلی افزوده نشده است.",
        "",
        "| مؤلفه | وضعیت در App | ارتباط API مستقیم |",
        "|---|---|---|",
    ]
    for row in panels:
        lines.append(
            f"| {row['component']} | {'فعال/وابستگی App' if row['mounted_from_App'] else 'موجود ولی mountنشده'} | {', '.join(row['client_functions']) or 'callback/data از والد؛ App/WorkbenchDrawer'} |"
        )
    lines += [
        "",
        "پنج ابزار اصلی Projects، Data Sources، History، Plugins و Settings؛ Inspector شامل Summary، Layers، Outputs، Tables، Documents، Trace و Raw است. MapStage، modalهای upload/اتصال/edit/delete/preview و TopQueryBar حفظ شده‌اند. Settings برخی کارت‌های Planned دارد؛ CSV/Table و WMS ثبت metadata هستند و نباید اجرای کامل ingestion/rendering معرفی شوند. WeightsPanel و FeedbackPanel مؤلفه‌های موجود با API واقعی‌اند، ولی baseline آن‌ها را مستقیماً در App mount نمی‌کند. UI به‌تنهایی مجوز سرور نیست.",
    ]
    (ROOT / "docs/HOST_API_MATRIX.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
