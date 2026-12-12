import { useMemo, useState } from "react";

function createRequestId() {
  const suffix = Math.random().toString(16).slice(2, 8);
  return `req-ui-${Date.now()}-${suffix}`;
}

const QUERY_PRESETS = [
  {
    id: "ndvi",
    title: "NDVI Analysis",
    subtitle: "Calculate NDVI from raster imagery",
    recommendedInput: "raster",
    query:
      "Calculate NDVI from the input image and return a map layer.",
    bandMap: {
      red: 1,
      nir: 2,
    },
  },
  {
    id: "vegetation_mask",
    title: "Vegetation Mask",
    subtitle: "Extract vegetation mask",
    recommendedInput: "raster",
    query:
      "Extract vegetation using NDVI and produce a vegetation mask.",
    bandMap: {
      red: 1,
      nir: 2,
    },
  },
  {
    id: "vegetation_polygons",
    title: "Vegetation Polygons",
    subtitle: "Convert vegetation mask to polygons",
    recommendedInput: "raster",
    query:
      "Extract vegetation from the raster and convert vegetation areas to polygons.",
    bandMap: {
      red: 1,
      nir: 2,
    },
  },
  {
    id: "raster_to_vector",
    title: "Raster to Vector",
    subtitle: "Convert classified raster to vector",
    recommendedInput: "raster",
    query:
      "Convert valid raster values to vector polygons.",
    bandMap: {},
  },
  {
    id: "vector_inspection",
    title: "Vector Inspection",
    subtitle: "Inspect and summarize vector data",
    recommendedInput: "vector",
    query:
      "Inspect the input vector layer and report geometry types, feature count and extent.",
    bandMap: {},
  },
  {
    id: "custom",
    title: "Custom Query",
    subtitle: "Custom query",
    recommendedInput: "any",
    query: "",
    bandMap: {},
  },
];

function normalizeUploadKind(kind) {
  const value = String(kind || "").toLowerCase();

  if (value.includes("vector")) return "vector";
  if (value.includes("raster")) return "raster";

  return value || "unknown";
}

export default function QueryPanel({
  project,
  uploads,
  onSubmit,
  loading,
  upload,
  selectedUpload,
}) {
  const [presetId, setPresetId] = useState("ndvi");
  const [query, setQuery] = useState(QUERY_PRESETS[0].query);
  const [requestId, setRequestId] = useState(() => createRequestId());
  const [inputMode, setInputMode] = useState("selected_upload");
  const [uploadRef, setUploadRef] = useState("");
  const [inputsText, setInputsText] = useState(
    JSON.stringify(
      {
        raster: {
          data: [
            [
              [1, 1, 1],
              [1, 1, 1],
            ],
            [
              [2, 1, 4],
              [1, 3, 0.5],
            ],
          ],
          metadata: {
            crs: "EPSG:3857",
            transform: [10, 0, 100, 0, -10, 200],
            nodata: -9999,
          },
        },
      },
      null,
      2
    )
  );
  const [bandMapText, setBandMapText] = useState(
    JSON.stringify(QUERY_PRESETS[0].bandMap, null, 2)
  );
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showPreview, setShowPreview] = useState(false);
  const [error, setError] = useState("");

  const activePreset = useMemo(() => {
    return QUERY_PRESETS.find((item) => item.id === presetId) || QUERY_PRESETS[0];
  }, [presetId]);

  const safeUploads = useMemo(() => {
    return Array.isArray(uploads) ? uploads : [];
  }, [uploads]);

  const projectUploads = useMemo(() => {
    if (!project?.uploads?.length) return [];

    const allowedIds = new Set(project.uploads);

    return safeUploads.filter((item) => allowedIds.has(item.upload_id));
  }, [project, safeUploads]);

  const activeUpload = useMemo(() => {
    if (selectedUpload?.upload_id) return selectedUpload;

    if (uploadRef) {
      return projectUploads.find((item) => item.upload_id === uploadRef) || null;
    }

    return null;
  }, [selectedUpload, uploadRef, projectUploads]);

  const selectedUploadKind = normalizeUploadKind(activeUpload?.kind);

  const [trackedUpload, setTrackedUpload] = useState(upload);
  if (trackedUpload !== upload) {
    setTrackedUpload(upload);
    if (upload?.upload_id) {
      setUploadRef(upload.upload_id);
      setInputMode("selected_upload");
    }
  }

  const [trackedSelectedUpload, setTrackedSelectedUpload] = useState(selectedUpload);
  if (trackedSelectedUpload !== selectedUpload) {
    setTrackedSelectedUpload(selectedUpload);
    if (selectedUpload?.upload_id) {
      setUploadRef(selectedUpload.upload_id);
      setInputMode("selected_upload");
    }
  }

  function handlePresetChange(nextPresetId) {
    const nextPreset =
      QUERY_PRESETS.find((item) => item.id === nextPresetId) ||
      QUERY_PRESETS[0];

    setPresetId(nextPreset.id);

    if (nextPreset.query) {
      setQuery(nextPreset.query);
    }

    setBandMapText(JSON.stringify(nextPreset.bandMap || {}, null, 2));

    if (nextPreset.recommendedInput === "raster") {
      setInputMode("selected_upload");
    } else if (nextPreset.recommendedInput === "vector") {
      setInputMode("selected_upload");
    }

    setError("");
  }

  function buildInputs() {
    if (inputMode === "selected_upload") {
      if (!uploadRef.trim()) {
        throw new Error("Select a project upload first.");
      }

      const item =
        projectUploads.find((entry) => entry.upload_id === uploadRef.trim()) ||
        activeUpload;

      const kind = normalizeUploadKind(item?.kind);

      if (kind === "vector") {
        return {
          vector_ref: uploadRef.trim(),
        };
      }

      return {
        raster_ref: uploadRef.trim(),
      };
    }

    if (inputMode === "raster_ref") {
      if (!uploadRef.trim()) {
        throw new Error("raster_ref is empty.");
      }

      return {
        raster_ref: uploadRef.trim(),
      };
    }

    if (inputMode === "vector_ref") {
      if (!uploadRef.trim()) {
        throw new Error("vector_ref is empty.");
      }

      return {
        vector_ref: uploadRef.trim(),
      };
    }

    if (inputMode === "json") {
      try {
        return JSON.parse(inputsText);
      } catch (err) {
        throw new Error(`Invalid inputs JSON: ${err.message}`, { cause: err });
      }
    }

    throw new Error(`Invalid input mode: ${inputMode}`);
  }

  function buildBandMap() {
    try {
      const value = JSON.parse(bandMapText || "{}");

      if (!value || typeof value !== "object" || Array.isArray(value)) {
        throw new Error("band_map must be an object.");
      }

      return value;
    } catch (err) {
      throw new Error(`Invalid band_map JSON: ${err.message}`, { cause: err });
    }
  }

  function buildPayload() {
    if (!project?.project_id) {
      throw new Error("Select an active project first.");
    }

    if (!query.trim()) {
      throw new Error("Query text is empty.");
    }

    const inputs = buildInputs();
    const bandMap = buildBandMap();

    return {
      query: query.trim(),
      request_id: requestId.trim() || undefined,
      inputs,
      band_map: bandMap,
      metadata: {
        project_id: project.project_id,
        query_preset: presetId,
        selected_upload_id: uploadRef || null,
      },
      user_context: {
        source: "frontend-professional-query-builder",
        input_mode: inputMode,
        preset_id: presetId,
      },
    };
  }

  function handleSubmit(event) {
    event.preventDefault();
    setError("");

    try {
      const payload = buildPayload();
      onSubmit(payload);
    } catch (err) {
      setError(err.message);
    }
  }

  let previewPayload;

  try {
    previewPayload = buildPayload();
  } catch {
    previewPayload = null;
  }

  const presetWarning =
    activePreset.recommendedInput === "raster" &&
    selectedUploadKind === "vector"
      ? "This preset usually requires raster data, but the selected upload is a vector."
      : activePreset.recommendedInput === "vector" &&
        selectedUploadKind === "raster"
      ? "This preset usually requires vector data, but the selected upload is a raster."
      : "";

  return (
    <section className="panel-card query-builder-card">
      <div className="panel-card-header">
        <div>
          <h2>Professional Query Builder</h2>
          <p>
            Run spatial workflows using presets, project inputs and an editable payload.
          </p>
        </div>

        <span className="status-badge">
          {project ? "Project Ready" : "No Project"}
        </span>
      </div>

      <form onSubmit={handleSubmit} className="form">
        <div className="query-section">
          <div className="query-section-title">
            <span>1</span>
            <div>
              <h3>Select analysis type</h3>
              <p>Choose a preset or write a custom query.</p>
            </div>
          </div>

          <div className="preset-grid">
            {QUERY_PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                className={`preset-card ${
                  presetId === preset.id ? "active" : ""
                }`}
                onClick={() => handlePresetChange(preset.id)}
              >
                <strong>{preset.title}</strong>
                <span>{preset.subtitle}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="query-section">
          <div className="query-section-title">
            <span>2</span>
            <div>
              <h3>Query text</h3>
              <p>Describe your spatial request in natural language.</p>
            </div>
          </div>

          <label>
            Query
            <textarea
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              rows={5}
              placeholder="For example: extract vegetation from the image and generate polygons"
            />
          </label>
        </div>

        <div className="query-section">
          <div className="query-section-title">
            <span>3</span>
            <div>
              <h3>Input data</h3>
              <p>Use project uploads or provide manual inputs.</p>
            </div>
          </div>

          <div className="form-grid two">
            <label>
              Input Mode
              <select
                value={inputMode}
                onChange={(event) => setInputMode(event.target.value)}
              >
                <option value="selected_upload">Select project upload</option>
                <option value="raster_ref">Manual raster_ref</option>
                <option value="vector_ref">Manual vector_ref</option>
                <option value="json">Manual JSON</option>
              </select>
            </label>

            <label>
              Request ID
              <div className="inline-field">
                <input
                  value={requestId}
                  onChange={(event) => setRequestId(event.target.value)}
                  placeholder="Optional"
                  dir="ltr"
                />
                <button
                  type="button"
                  className="ghost-button"
                  onClick={() => setRequestId(createRequestId())}
                >
                  New
                </button>
              </div>
            </label>
          </div>

          {inputMode !== "json" && (
            <>
              <label>
                Upload / Reference
                <select
                  value={uploadRef}
                  onChange={(event) => setUploadRef(event.target.value)}
                >
                  <option value="">-- Select upload --</option>
                  {projectUploads.map((item) => (
                    <option key={item.upload_id} value={item.upload_id}>
                      {item.kind} | {item.filename} | {item.upload_id}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Reference ID
                <input
                  value={uploadRef}
                  onChange={(event) => setUploadRef(event.target.value)}
                  dir="ltr"
                  placeholder="upl-..."
                />
              </label>
            </>
          )}

          {activeUpload && (
            <div className="selected-data-card">
              <div>
                <span>Selected data</span>
                <strong>{activeUpload.filename || activeUpload.upload_id}</strong>
              </div>
              <div className="browser-item-tags">
                <span className="tag">{activeUpload.kind}</span>
                <span className="tag mono">{activeUpload.upload_id}</span>
              </div>
            </div>
          )}

          {presetWarning && <div className="alert warning">{presetWarning}</div>}

          {inputMode === "json" && (
            <label>
              Inputs JSON
              <textarea
                value={inputsText}
                onChange={(event) => setInputsText(event.target.value)}
                rows={12}
                className="code"
                dir="ltr"
              />
            </label>
          )}
        </div>

        <div className="query-section">
          <button
            type="button"
            className="ghost-button section-toggle"
            onClick={() => setShowAdvanced((value) => !value)}
          >
            {showAdvanced ? "Hide advanced settings" : "Show advanced settings"}
          </button>

          {showAdvanced && (
            <div className="advanced-panel">
              <label>
                band_map JSON
                <textarea
                  value={bandMapText}
                  onChange={(event) => setBandMapText(event.target.value)}
                  rows={6}
                  className="code"
                  dir="ltr"
                />
              </label>

              <p className="field-hint">
                For NDVI, band_map usually includes red and nir. Example:
                <span dir="ltr"> {"{ red: 1, nir: 2 }"}</span>
              </p>
            </div>
          )}
        </div>

        {error && <div className="alert error">{error}</div>}

        <div className="query-actions">
          <button type="submit" disabled={loading || !project}>
            {loading ? "Running query…" : "Run spatial analysis"}
          </button>

          <button
            type="button"
            className="ghost-button"
            onClick={() => setShowPreview((value) => !value)}
          >
            {showPreview ? "Close preview" : "Show payload"}
          </button>
        </div>

        {showPreview && (
          <div className="payload-preview">
            {previewPayload ? (
              <pre className="json-box" dir="ltr">
                {JSON.stringify(previewPayload, null, 2)}
              </pre>
            ) : (
              <div className="empty-state compact">
                Fix the form errors to display the preview.
              </div>
            )}
          </div>
        )}
      </form>
    </section>
  );
}
