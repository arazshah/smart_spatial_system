import { request, API_BASE_URL } from './transport';
export { configureApi, ApiError, isAuthError, hostAllows, downloadArtifact } from './transport';
import { downloadArtifact } from './transport';

async function uploadFile(path, file, extraFields = {}) {
  const formData = new FormData();
  formData.append("file", file);

  Object.entries(extraFields).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      formData.append(key, String(value));
    }
  });

  return request(path, {
    method: "POST",
    body: formData,
  });
}

export function getHealth() {
  return request("/health");
}


export function getRuntimeSettings() {
  return request("/settings/runtime");
}

export function listPlugins() {
  return request("/plugins");
}

export function getPlugin(pluginId) {
  return request(`/plugins/${encodeURIComponent(pluginId)}`);
}

export function updatePluginState(pluginId, enabled) {
  return request(`/plugins/${encodeURIComponent(pluginId)}`, {
    method: "PATCH",
    body: JSON.stringify({ enabled: Boolean(enabled) }),
  });
}

export function runQuery(payload) {
  return request("/query", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function submitFeedback(payload) {
  return request("/feedback", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listRequests() {
  return request("/requests");
}

export function getRequest(requestId) {
  return request(`/requests/${encodeURIComponent(requestId)}`);
}

export function getMapLayers(requestId) {
  return request(`/requests/${encodeURIComponent(requestId)}/map-layers`);
}

export function getOutputManifest(requestId) {
  return request(`/requests/${encodeURIComponent(requestId)}/outputs`);
}

export function listOutputFiles(requestId) {
  return request(`/requests/${encodeURIComponent(requestId)}/outputs/files`);
}

export function outputFileUrl(requestId, filename) {
  return `${API_BASE_URL}/requests/${encodeURIComponent(
    requestId
  )}/outputs/files/${encodeURIComponent(filename)}`;
}

export function getWeights() {
  return request("/weights");
}

export function saveWeights() {
  return request("/weights/save", {
    method: "POST",
  });
}

export function reloadWeights() {
  return request("/weights/reload", {
    method: "POST",
  });
}

export function uploadRaster(file, projectId) {
  return uploadFile("/uploads/raster", file, { project_id: projectId });
}

export function uploadVector(file, projectId) {
  return uploadFile("/uploads/vector", file, { project_id: projectId });
}

export function uploadFileByKind(kind, file, projectId) {
  if (kind === "raster") {
    return uploadRaster(file, projectId);
  }

  if (kind === "vector") {
    return uploadVector(file, projectId);
  }

  throw new Error(`Unsupported upload kind: ${kind}`);
}

export function listUploads() {
  return request("/uploads");
}

export function createProject(payload) {
  return request("/projects", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listProjects() {
  return request("/projects");
}

export function getProject(projectId) {
  return request(`/projects/${encodeURIComponent(projectId)}`);
}


export function listProjectDataSources(projectId) {
  return request(`/projects/${encodeURIComponent(projectId)}/data-sources`);
}

export function getDataSource(uploadId) {
  return request(`/data-sources/${encodeURIComponent(uploadId)}`);
}

export function previewDataSource(uploadId) {
  return request(`/data-sources/${encodeURIComponent(uploadId)}/preview`);
}

export function updateDataSource(uploadId, payload) {
  return request(`/data-sources/${encodeURIComponent(uploadId)}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteDataSource(uploadId) {
  return request(`/data-sources/${encodeURIComponent(uploadId)}`, {
    method: "DELETE",
  });
}


export { API_BASE_URL };


// ── Data Source Manager: External Sources ──────────────────────

export function registerPostGISSource(payload) {
  return request("/data-sources/postgis", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function registerWFSSource(payload) {
  return request("/data-sources/wfs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function registerURLSource(payload) {
  return request("/data-sources/url", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listConnectors() {
  return request("/connectors");
}


export function registerCSVTableSource(payload) {
  return request("/data-sources/csv-table", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function registerWMSSource(payload) {
  return request("/data-sources/wms", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getPluginConfig(pluginId) {
  return request(`/plugins/${encodeURIComponent(pluginId)}/config`);
}

export function updatePluginConfig(pluginId, payload) {
  return request(`/plugins/${encodeURIComponent(pluginId)}/config`, {
    method: 'PUT', body: JSON.stringify(payload),
  });
}
export function downloadOutputFile(requestId, filename, options) {
  return downloadArtifact(`/requests/${encodeURIComponent(requestId)}/outputs/files/${encodeURIComponent(filename)}`, options);
}
export function downloadDocument(requestId, filename, options) {
  return downloadArtifact(`/requests/${encodeURIComponent(requestId)}/documents/${encodeURIComponent(filename)}`, options);
}
export function downloadUpload(uploadId, options) {
  return downloadArtifact(`/uploads/${encodeURIComponent(uploadId)}/file`, options);
}
