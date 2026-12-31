/* Design review only. All runs, datasets, questions and outcomes below are labeled samples. */
let sampleRunState = 'queued';
let sampleRunRevision = 0;
let samplePinned = false;
let sampleDraftReady = false;
let sampleGoalPreview = false;
let samplePlanPermission = false;
let sampleAnswer = '';
let sampleMode = 'adaptive';
let sampleResultState = 'partially_succeeded';
let sampleConnection = 'connected';
let sampleObserve = true;
let sampleConversation = 'study-01';
let samplePreference = 'meters';

const v3Pill = (label, tone = 'blue') => `<span class="pill ${tone}">${label}</span>`;
const v3Section = (icon, title, body, extra = '') => `<section class="surface v3-panel"><div class="section-title">${ico(icon)}<h2>${title}</h2>${extra}</div>${body}</section>`;

analysis = function analysisV3() {
  return `<div class="page v3-page">${heading('Build an analysis','Define the question and its named inputs before requesting execution.')}
    <div class="v3-stagebar"><span class="v3-stage done">01&nbsp; Select data</span><span class="v3-stage active">02&nbsp; Define goal</span><span class="v3-stage">03&nbsp; Observe run</span><span class="v3-stage">04&nbsp; Review evidence</span></div>
    <div class="v3-grid"><div class="v3-stack">
      ${v3Section('workflow','Analysis mode',`<div class="v3-mode-picker" role="group" aria-label="Analysis mode"><button data-v3="mode:adaptive" aria-pressed="${sampleMode==='adaptive'}" class="${sampleMode==='adaptive'?'selected':''}">${ico('sparkles')}<strong>Adaptive analysis</strong><small>Goal coverage, clarification and durable run</small></button><button data-v3="mode:standard" aria-pressed="${sampleMode==='standard'}" class="${sampleMode==='standard'?'selected':''}">${ico('workflow')}<strong>Standard query</strong><small>Existing request contract</small></button></div><p class="fine">Design preview. Availability comes from the authenticated host capability contract.</p>`)}
      ${v3Section('database','Named inputs',`<div class="v3-input-row"><div class="v3-input-icon">${ico('layers')}</div><div><strong>sites</strong><small>Neighborhood boundaries · Sample vector upload</small></div>${v3Pill('Selected sample','teal')}</div><label class="v3-check"><input type="checkbox" id="v3-input-confirm"><span>I reviewed this dataset, its CRS and its role as <strong>sites</strong>.</span></label><p class="fine">A real run binds an authorized upload reference. A map preview is never submitted as the full dataset.</p>`)}
      ${v3Section('target','Goal and requirements',`<label for="v3-query">What should this analysis answer?<textarea id="v3-query" rows="3">Find sites with value above 10 and map the accepted results.</textarea></label><div class="v3-requirement"><span class="v3-requirement-dot"></span><div><strong>Required output</strong><small>Filter the selected sites and return a vector layer with evidence.</small></div>${v3Pill('Mandatory','blue')}</div><p class="fine">The goal stays fixed during execution. A goal change needs a separate revision and a validated plan.</p>`)}
    </div><aside class="v3-stack">
      ${v3Section('search','Contract review',`<dl class="v3-facts"><div><dt>Input binding</dt><dd>sites → selected vector upload</dd></div><div><dt>Execution</dt><dd>${sampleMode==='adaptive'?'Adaptive run':'Standard request'}</dd></div><div><dt>Measurement</dt><dd>Not requested</dd></div><div><dt>Host permission</dt><dd>Illustrative only</dd></div></dl><div class="notice info">${ico('circle-help')}This is a sample contract review, not a server approved plan.</div><div class="v3-actions"><button class="button" data-v3="preview-contract">Review sample contract</button><button class="button primary" data-v3="start-run" ${sampleDraftReady&&sampleMode==='adaptive'?'':'disabled'}>${ico('play')}Start sample run</button></div><p class="fine" role="status">${sampleMode==='standard'?'The standard query uses its existing request contract; this preview focuses on adaptive states.':sampleDraftReady?'Sample inputs reviewed. The real product still checks host capabilities and validation.':'Review the selected input and sample contract to continue.'}</p>`)}
      ${v3Section('lock-keyhole','Execution boundaries',`<p class="muted">The host decides the authorized scope, operation policy and budget. A connection error never silently starts another run.</p><div class="v3-compact-list"><span>${ico('lock-keyhole')} Server-owned scope</span><span>${ico('refresh-cw')} Idempotent submission</span><span>${ico('circle-help')} Clarification before uncertain action</span></div>`)}
    </aside></div></div>`;
};

const v3StatusText = {
  queued: ['Queued','The host accepted this sample run. No progress percentage is available.','blue'],
  running: ['Running','Accepted steps and requirement evidence are checked as the run proceeds.','blue'],
  waiting_for_input: ['Input needed','Answer the current question to continue this sample run.','amber'],
  cancel_requested: ['Cancellation requested','The worker stops at a safe boundary; completion must be reconciled.','amber'],
  succeeded: ['Completed','All sample mandatory requirements were satisfied.','teal'],
  partially_succeeded: ['Partially completed','Accepted outputs are available; one requirement remains unmet.','amber'],
  blocked: ['Blocked','A required condition could not be established. Review the reason before a new run.','red'],
  failed: ['Failed','The host reported a terminal execution failure.','red'],
  cancelled: ['Cancelled','The host confirmed cancellation.','red'],
};

execution = function executionV3() {
  const [label, description, tone] = v3StatusText[sampleRunState];
  const waiting = sampleRunState === 'waiting_for_input';
  const terminal = ['succeeded','partially_succeeded','blocked','failed','cancelled'].includes(sampleRunState);
  return `<div class="page v3-page">${heading('Observe your analysis','A durable run keeps its identity while the browser connection changes.')}
    <div class="v3-stagebar"><span class="v3-stage done">01&nbsp; Select data</span><span class="v3-stage done">02&nbsp; Define goal</span><span class="v3-stage active">03&nbsp; Observe run</span><span class="v3-stage">04&nbsp; Review evidence</span></div>
    <div class="v3-grid"><div class="v3-stack">
      ${v3Section('workflow','Run status',`<div class="v3-status-head"><div><span class="v3-eyebrow">SAMPLE RUN · demo-run-01</span><h3>${label}</h3><p>${description}</p></div>${v3Pill(label,tone)}</div><div class="v3-meta-row"><span>${ico('database')} Vector input: sites</span><span>${ico('history')} Revision ${sampleRunRevision}</span><span>${ico('globe')} ${sampleConnection==='connected'?'Connection active':'Connection unavailable'}</span></div>${sampleConnection==='offline'?'<div class="notice info" role="status">The connection is unavailable. The server run status is unknown; do not start a duplicate run.</div>':''}<div class="v3-actions"><button class="button" data-v3="observe-toggle">${sampleObserve?'Stop observing':'Resume observing'}</button><button class="button" data-v3="request-cancel" ${terminal||sampleRunState==='cancel_requested'?'disabled':''}>Request cancellation</button><button class="button primary" data-a="go:results" ${terminal?'':'disabled'}>Review result</button></div><p class="fine">Stopping observation only stops updates in this browser. Requesting cancellation asks the server to stop at a safe boundary.</p>`)}
      ${waiting?v3Section('circle-help','Clarification needed',`<div class="v3-question"><span class="v3-eyebrow">QUESTION ID · sample-question-01</span><h3>Which field should be used for the numeric filter?</h3><p>The sample goal needs an explicit field and threshold before continuing.</p></div><label for="v3-answer">Your answer<input id="v3-answer" value="${sampleAnswer}" placeholder="e.g. Filter value greater than 10"></label><div class="v3-actions"><span class="fine">Expected revision ${sampleRunRevision}</span><button class="button primary" data-v3="answer-question">Send sample answer</button></div><p class="fine">A real 409 conflict refreshes the run and its question. It does not retry the old answer automatically.</p>`):v3Section('history','Event timeline',`<ol class="v3-timeline"><li><span></span><div><strong>Run accepted</strong><small>Sample event · queued</small></div></li><li><span></span><div><strong>${sampleRunState==='queued'?'Waiting for worker':label}</strong><small>Sample event · revision ${sampleRunRevision}</small></div></li></ol><p class="fine">The server event cursor paginates actual transitions. This preview does not imply a measured percent or every internal step.</p>`)}
    </div><aside class="v3-stack">
      ${v3Section('sliders-horizontal','Review run states',`<p class="fine">Design controls · sample only</p><label>Server state<select id="v3-run-state">${Object.keys(v3StatusText).map(key=>`<option value="${key}" ${key===sampleRunState?'selected':''}>${v3StatusText[key][0]}</option>`).join('')}</select></label><label>Connection<select id="v3-connection"><option value="connected" ${sampleConnection==='connected'?'selected':''}>Connected</option><option value="offline" ${sampleConnection==='offline'?'selected':''}>Offline</option></select></label><p class="fine">The production interface never lets a browser choose the server state.</p>`)}
      ${v3Section('workflow','Goal revision',`<p class="muted">Changing a fixed goal requires a new revision and a server validated QuerySpec. The current public API expects both.</p><label class="v3-check"><input type="checkbox" id="v3-plan-permission" ${samplePlanPermission?'checked':''}><span>Show host plan editing capability in this preview</span></label><div class="v3-requirement"><div><strong>Requested change</strong><small>Add a required result table</small></div>${v3Pill(samplePlanPermission?'Review available':'Host permission required',samplePlanPermission?'blue':'amber')}</div><button class="button" data-v3="preview-revision" ${samplePlanPermission?'':'disabled'}>Preview revision request</button>${sampleGoalPreview?'<div class="notice info">Sample revision preview: expected revision '+sampleRunRevision+'. Submission remains unavailable without a validated server QuerySpec.</div>':''}`)}
    </aside></div></div>`;
};

const v3Coverage = {
  succeeded: [['Filter selected sites','satisfied'],['Create vector output','satisfied'],['Record accepted evidence','satisfied']],
  partially_succeeded: [['Filter selected sites','satisfied'],['Create vector output','satisfied'],['Record all evidence','unmet']],
  blocked: [['Filter selected sites','unknown'],['Create vector output','unknown'],['Record accepted evidence','unknown']],
};

results = function resultsV3() {
  const status = sampleResultState;
  const complete = status === 'succeeded';
  const blocked = status === 'blocked';
  const label = complete?'Complete':blocked?'Blocked':'Partial result';
  const tone = complete?'teal':blocked?'red':'amber';
  const requirements = v3Coverage[status];
  return `<div class="page v3-page">${heading('Review the evidence','Sample run · explicit vector input · accepted outputs only')}
    <div class="v3-result-head"><div><span class="v3-eyebrow">SAMPLE RUN · demo-run-01</span><h2>${label}</h2><p>${complete?'All sample requirements were met.':blocked?'No accepted output is available in this sample state.':'The accepted output is usable, while one requirement remains unmet.'}</p></div><div class="v3-actions">${v3Pill(label,tone)}<button class="button" data-v3="pin-run" aria-pressed="${samplePinned}">${ico('check')}${samplePinned?'Pinned':'Pin sample run'}</button></div></div>
    <div class="v3-result-grid"><section class="surface v3-panel"><div class="section-title">${ico('target')}<h2>Requirement coverage</h2></div><div class="v3-coverage-list">${requirements.map(([text,outcome])=>`<div><span class="v3-coverage-mark ${outcome}">${ico(outcome==='satisfied'?'check':outcome==='unmet'?'circle-alert':'circle-help')}</span><strong>${text}</strong>${v3Pill(outcome==='satisfied'?'Satisfied':outcome==='unmet'?'Unmet':'Unknown',outcome==='satisfied'?'teal':'amber')}</div>`).join('')}</div><div class="notice ${blocked?'error':'info'}">${blocked?'A mandatory precondition was not established. Review the inputs or ask for clarification.':complete?'All shown requirements are sample satisfied states.':'The missing evidence remains visible; partial is not full success.'}</div></section><aside class="surface v3-panel"><div class="section-title">${ico('map')}<h2>Accepted output</h2></div>${blocked?'<div class="v3-output-empty">No accepted layer or file is available.</div>':`<div class="v3-accepted"><div class="v3-accepted-icon">${ico('layers')}</div><div><strong>Filtered sites</strong><small>Sample accepted vector artifact</small></div></div><p class="fine">Map and download actions are enabled only for accepted artifacts returned by the host.</p><button class="button" data-a="go:map">Inspect sample map</button>`}</aside></div>
    <nav class="results-tabs" aria-label="Sample result views">${[['Summary','chart-no-axes-column'],['Table','table-2'],['Files','download']].map(([t,i])=>`<button class="${tab===t?'active':''}" data-a="tab:${t}">${ico(i)}${t}</button>`).join('')}</nav>
    ${tab==='Summary'?v3Section('search','Evidence and provenance',`<p class="muted">The server supplies accepted step evidence, warnings and provenance. Confidence is not a probability that the spatial conclusion is correct.</p><details class="advanced"><summary>Execution details</summary><p>Sample plan revision ${sampleRunRevision}; no live analysis or GIS measurement was performed in this prototype.</p></details>`):tab==='Table'?`<div class="table-panel"><div class="table-scroll"><table><thead><tr><th>Sample feature</th><th>Status</th><th>Source</th></tr></thead><tbody>${blocked?'<tr><td colspan="3">No accepted table is available.</td></tr>':'<tr><td>Sample site A</td><td>Accepted</td><td>Sample vector output</td></tr>'}</tbody></table></div></div>`:v3Section('download','Files',blocked?'<p class="muted">No accepted file is available.</p>':`<div class="v3-accepted"><div class="v3-accepted-icon">${ico('file-json')}</div><div><strong>filtered-sites.geojson</strong><small>Sample accepted artifact · Size not supplied</small></div><button class="button" disabled>Preview only</button></div><p class="fine">Real downloads require authenticated transport and a valid artifact ID.</p>`)}
    <div class="v3-review-control"><span>Design review · outcome</span><select id="v3-result-state" aria-label="Choose sample result outcome"><option value="succeeded" ${complete?'selected':''}>Complete</option><option value="partially_succeeded" ${!complete&&!blocked?'selected':''}>Partial</option><option value="blocked" ${blocked?'selected':''}>Blocked</option></select></div></div>`;
};

historyView = function historyV3() {
  return `<div class="page v3-page">${heading('Your analysis history','Runs belong to an authorized project or conversation context.')}
    <div class="v3-history-note">${ico('lock-keyhole')}Project-scoped history requires a host endpoint. This design review uses labeled sample rows and no inferred totals.</div>
    <div class="table-panel"><div class="table-scroll"><table><thead><tr><th>Analysis</th><th>Mode</th><th>Status</th><th>Context</th><th>Action</th></tr></thead><tbody><tr><td><strong>Filter selected sites</strong><small class="v3-table-sub">${samplePinned?'Pinned · ':''}Sample run ID demo-run-01</small></td><td>Adaptive</td><td>${v3Pill('Partial','amber')}</td><td>Sample project</td><td>${btn('Open run','go:execution','small','arrow-up-right')}</td></tr><tr><td><strong>Show neighborhood boundaries</strong><small class="v3-table-sub">Sample legacy request</small></td><td>Standard</td><td>${v3Pill('Complete','teal')}</td><td>Sample project</td><td>${btn('Open result','go:results','small','arrow-up-right')}</td></tr></tbody></table></div><div class="table-footer">Loaded sample page only · No total inferred</div></div><p class="fine">An empty project stays empty; account-wide history is not substituted.</p></div>`;
};

preferences = function preferencesV3() {
  return `<div class="page v3-page">${heading('Workspace preferences','Control display and conversation choices independently.')}
    <div class="settings-layout">${settingsNav()}<div class="v3-stack">${v3Section('sliders-horizontal','Display',`<p class="muted">Layout choices affect this preview only.</p><div class="setting-row"><div><h3>Workspace density</h3><p>Spacing in lists and panels.</p></div><select id="v3-density"><option>Comfortable</option><option>Compact</option></select></div><div class="setting-row"><div><h3>Time zone</h3><p>Used only for server timestamps.</p></div><select id="v3-timezone"><option>UTC</option><option>Browser local</option></select></div>`)}${v3Section('circle-help','Conversation preferences',`<p class="muted">These preferences are saved only if the host enables the scoped conversation API.</p><label>Conversation ID<input readonly value="${sampleConversation}"></label><label>Preferred unit<select id="v3-unit"><option value="meters" ${samplePreference==='meters'?'selected':''}>Meters</option><option value="kilometers" ${samplePreference==='kilometers'?'selected':''}>Kilometers</option></select></label><label class="v3-check"><input type="checkbox" id="v3-optout"><span>Do not retain conversation preferences</span></label><div class="v3-actions"><button class="button primary" data-v3="save-preferences">Apply sample preference</button></div><p class="fine">No account token, secret or analysis geometry is stored by this prototype.</p>`)}</div></div></div>`;
};

document.addEventListener('click', event => {
  const target = event.target.closest('[data-v3]');
  if (!target) return;
  const action = target.dataset.v3;
  if (action.startsWith('mode:')) { sampleMode = action.slice(5); sampleDraftReady = false; render(); return; }
  if (action === 'preview-contract') {
    if (!document.querySelector('#v3-input-confirm')?.checked) { notify('Confirm the selected sample input first.'); return; }
    sampleDraftReady = true; render(); notify('Sample contract reviewed. No server plan was requested.'); return;
  }
  if (action === 'start-run') { if (sampleMode !== 'adaptive' || !sampleDraftReady) return; sampleRunState = 'queued'; sampleRunRevision = 0; sampleObserve = true; go('execution'); notify('Sample run preview. No request was submitted.'); return; }
  if (action === 'observe-toggle') { sampleObserve = !sampleObserve; render(); return; }
  if (action === 'request-cancel') { sampleRunState = 'cancel_requested'; sampleRunRevision += 1; render(); return; }
  if (action === 'answer-question') {
    const value = document.querySelector('#v3-answer')?.value.trim();
    if (!value) { notify('Enter a sample answer.'); return; }
    sampleAnswer = value; sampleRunState = 'running'; sampleRunRevision += 1; render(); notify('Sample answer accepted at the current revision.'); return;
  }
  if (action === 'preview-revision') { sampleGoalPreview = true; render(); return; }
  if (action === 'pin-run') { samplePinned = !samplePinned; render(); return; }
  if (action === 'save-preferences') { samplePreference = document.querySelector('#v3-unit')?.value || 'meters'; notify('Sample preference applied in this tab only.'); render(); }
});

document.addEventListener('change', event => {
  if (event.target.id === 'v3-run-state') { sampleRunState = event.target.value; sampleRunRevision += 1; render(); }
  if (event.target.id === 'v3-connection') { sampleConnection = event.target.value; render(); }
  if (event.target.id === 'v3-plan-permission') { samplePlanPermission = event.target.checked; sampleGoalPreview = false; render(); }
  if (event.target.id === 'v3-result-state') { sampleResultState = event.target.value; render(); }
  if (event.target.id === 'v3-input-confirm') { sampleDraftReady = false; }
});

render();
