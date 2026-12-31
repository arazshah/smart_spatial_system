# Cartographic Workbench 0.10.1 plan

Source: `../specs/07-cartographic-workbench-0.10.1.md` and approved Cartographic Studio v2. Each phase follows test-first, implementation, review and verification.

1. **Design Gate:** update design config and prototype for adaptive run states, clarification, goal revision, coverage, pin and conversation preferences. Critic checks all routes, content, responsive and accessibility.
2. **API contract:** `frontend/src/api/adaptive.js` gains 0.10.1 event page, goal revision, pin and preferences with safe IDs/body limits. Transport remains shared. Contract tests use actual response shapes and errors.
3. **Run state:** `frontend/src/adaptive/useAdaptiveRun.js` consumes cursor pages, projects detail to public fields, preserves idempotency, aborts stale requests, distinguishes connection failure, responds to 409 and cancellation race. Unit tests cover boundaries.
4. **Product UI:** replace old `App.jsx` shell using approved tokens and local assets. Keep real project/data APIs, Leaflet geometry and download transport; implement full route navigation and responsive forms. Component tests first.
5. **Hosted integration:** explicit session/capability adapter and unavailable states; project/history pagination contract fixtures; no legacy endpoint inference. Browser QA for two scopes, refresh, submit, clarification, partial result and logout.
6. **Package and review:** independent security/Gate3.5; npm ci/test/lint/build/e2e, backend relevant tests; archive extraction, base/CSP smoke, manifest inventory/hash. Version bump follows proven deliverable; merge only after gates pass.

Gate2: accepted as implementable with explicit ownership: backend 0.10.1 is read-only for the frontend phase; hosted projection/session/history remain tracked dependencies, not fabricated UI behavior.
