# Cartographic Workbench 0.10.1 — spec

Status: approved direction; implementation in progress. Source: user approval 2026-12-28, Cartographic Studio v2, `v0.10.1` API and S3Geo handoff.

## Outcome

An English, LTR, responsive cloud GIS workbench covering projects, data intake, analysis, map, results, history and account. The visual system uses the approved navy rail, dominant map, white contextual surfaces, blue action, teal/amber spatial accents, Manrope and Lucide. No demo map or synthetic records appear as live product data.

## Functional contract

1. Session and host profile: loading, signed out, authenticated, expired, forbidden and degraded states from explicit host capability/session contract. Unknown hosted permissions fail closed. Self-hosted legacy routes retain their documented behavior.
2. Projects and data: real project selection and create; uploads, metadata, readiness, inspect, CRS, preview and supported connectors. Explicit dataset selection; no first-upload inference, unverified raster imagery or arbitrary URL loading.
3. Analysis modes: legacy `/query` and opt-in `/analysis-runs` chosen by explicit capability. The adaptive submission has query, named vector inputs, optional goal and conversation_id, Idempotency-Key. No automatic fallback or duplicate mutation on timeout.
4. Adaptive observe: use GET detail and event page `{schema_version,events,next_cursor}`. Render public-safe projection of run state only. Stop polling on unmount/logout/account change. 401/403/network are connection states, not terminal run failure.
5. Interaction: answer clarification with current `question_id` and `expected_revision`; 409 triggers fresh GET. Goal revision uses `expected_revision`, requirements and validated query_spec, only when host advertises safe plan editing. Cancellation is requested and reconciled; stop observing is a separate action. Pin and conversation preferences are explicit, scoped actions.
6. Results: coverage, warnings, accepted layers/files, trace and provenance displayed without claiming partial as full success. Only accepted artifacts are map/download eligible. Confidence is not described as probability of GIS correctness.
7. History: adaptive run ID and legacy request ID are distinct. Project-scoped pagination requires host contract; no global fallback or invented totals.
8. Account: host-owned sign-in/out/security/connections. No password collection in core UI. Runtime edits show 409 freeze during active runs.

## Backend 0.10.1 constraints

The API is opt-in and action-authorized. Public run detail currently carries internal payload, so UI must allowlist visible fields and hosted rollout needs an approved server projection. Raster/network adapters exist server-side but do not imply every UI workflow or host enablement; capability flags and validated metadata determine exposure. Automatic action remains disabled pending release gates. S3Geo checkout still requires separate wiring, auth, ACL, storage and gateway acceptance.

## Acceptance

- Desktop 1280 and touch mobile 375: all primary routes reachable, English/LTR, keyboard and focus usable, no shell overflow.
- Contract tests for both modes, event cursor, 409 revision, cancellation race, 401/403/network, auth scope, accepted-only downloads and unsafe URLs.
- Real browser tests with host fixtures; build/lint/unit green; extracted archive and entry inventory/hash verified.
- Gate2, Design Gate and independent Gate3.5/security reviews recorded. Release, host integration and live deploy reported separately.
