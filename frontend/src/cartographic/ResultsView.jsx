import { useState } from 'react';

const label = state => ({partially_succeeded:'Partial result',partial_success:'Partial result',succeeded:'Complete result',success:'Complete result',waiting_for_input:'Input needed',cancel_requested:'Cancellation requested',blocked:'Blocked',failed:'Failed',cancelled:'Cancelled',queued:'Queued',running:'Running'})[state] || 'Analysis result';
const rows = value => Array.isArray(value) ? value : [];

export default function ResultsView({adaptive,output,manifest,mapLayers,onMap,onDownloadAdaptive,onDownloadLegacy,onPin,onRevise,revisionAllowed,pinned,onNotice}) {
  const [tab,setTab] = useState('Summary');
  const [requirement,setRequirement] = useState('');
  const [querySpec,setQuerySpec] = useState('');
  const run = adaptive.run;
  const files = output?.artifacts?.length ? output.artifacts.map(item => ({id:item.id,name:item.title || item.name || item.id,adaptive:true})) : (manifest?.files || output?.outputs?.files || []).map(item => ({id:item.filename || item.name,name:item.filename || item.name,adaptive:false}));
  const tables = rows(output?.outputs?.tables);
  const coverage = output?.coverage || {};
  const submitRevision = async event => {
    event.preventDefault();
    try {const spec = JSON.parse(querySpec); await onRevise([{requirement_id:'user-revision',text:requirement.trim(),mandatory:true}],spec); setRequirement(''); setQuerySpec('');}
    catch(error) {onNotice(error instanceof SyntaxError ? 'Enter a valid JSON QuerySpec.' : error);}
  };
  return <section className="cg-page cg-results"><div className="cg-page-head"><div><span className="cg-eyebrow">ANALYSIS OUTPUT</span><h1>Results</h1><p>Review the answer, coverage and accepted outputs.</p></div>{run && <span className="cg-mode">{label(run.state)}</span>}</div>
    {adaptive.available && run && <div className="cg-run-card"><div><strong>Run {run.run_id}</strong><p>Server status: {label(run.state)} · Revision {run.revision}</p></div><div className="cg-button-row"><button type="button" onClick={adaptive.refresh}>Refresh</button><button type="button" onClick={adaptive.stopObserving} disabled={!adaptive.observing}>Stop observing</button><button type="button" onClick={() => adaptive.cancel().catch(onNotice)} disabled={!adaptive.cancelAllowed || adaptive.busy || ['succeeded','partially_succeeded','failed','blocked','cancelled','cancel_requested'].includes(run.state)}>{adaptive.cancelAllowed ? 'Request cancellation' : 'Cancellation unavailable'}</button><button type="button" onClick={onPin}>{pinned ? 'Unpin' : 'Pin run'}</button></div></div>}
    {run?.state === 'waiting_for_input' && <Clarification adaptive={adaptive} onNotice={onNotice}/ >}
    {revisionAllowed && run && <details className="cg-result-section cg-revision"><summary>Revise analysis goal</summary><p>Changes create a new server revision. QuerySpec is validated by the workspace before execution.</p><form onSubmit={submitRevision}><label>Requirement<input value={requirement} onChange={event => setRequirement(event.target.value)} maxLength={2000} required placeholder="Describe the required result"/></label><label>Validated QuerySpec JSON<textarea value={querySpec} onChange={event => setQuerySpec(event.target.value)} rows="5" required placeholder='{"operations": []}'/></label><button className="cg-primary" disabled={adaptive.busy || !requirement.trim() || !querySpec.trim()}>Submit goal revision</button></form></details>}
    {adaptive.error && <div role="alert" className="cg-notice">Connection needs attention. Refresh the run status before continuing.</div>}
    {output ? <><div className="cg-result-banner"><span className="cg-eyebrow">{label(output.run_state || output.status)}</span><h2>{output.answer || output.summary || 'Analysis response'}</h2><p>{label(output.run_state || output.status)} · {Object.keys(coverage).length} requirements tracked</p></div>
      <div className="cg-result-tabs" role="tablist" aria-label="Result views">{['Summary','Table','Files'].map(name => <button key={name} type="button" role="tab" aria-selected={tab===name} onClick={() => setTab(name)}>{name}</button>)}</div>
      {tab === 'Summary' && <div className="cg-result-grid"><section className="cg-result-section"><span className="cg-eyebrow">EVIDENCE</span><h2>Requirement coverage</h2>{Object.keys(coverage).length ? <div className="cg-coverage">{Object.entries(coverage).map(([key,value]) => <div key={key}><strong>{key}</strong><span className={value === 'satisfied' ? 'cg-positive' : 'cg-unknown'}>{String(value)}</span></div>)}</div> : <p>No requirement coverage was provided for this result.</p>}{output.warnings?.length ? <ul className="cg-warnings">{output.warnings.map((warning,index) => <li key={index}>{String(warning)}</li>)}</ul> : null}</section><section className="cg-result-section"><span className="cg-eyebrow">ACCEPTED OUTPUT</span><h2>Spatial products</h2><p>{output.layers?.length || mapLayers.length ? `${output.layers?.length || mapLayers.length} map layer(s) available` : 'No map layer was accepted for this result.'}</p>{output.layers?.length || mapLayers.length ? <button type="button" onClick={onMap}>Open map →</button> : null}<p>{files.length ? `${files.length} downloadable file(s)` : 'No downloadable files reported.'}</p>{files.length ? <button type="button" onClick={() => setTab('Files')}>View files →</button> : null}</section></div>}
      {tab === 'Table' && <section className="cg-result-section"><h2>Tables</h2>{tables.length ? <div className="cg-table-wrap"><table><thead><tr><th>Table</th><th>Details</th></tr></thead><tbody>{tables.map((item,index) => <tr key={index}><td>{item.name || `Table ${index+1}`}</td><td>{item.row_count ?? 'Available'}</td></tr>)}</tbody></table></div> : <p>No table was reported for this result.</p>}</section>}
      {tab === 'Files' && <section className="cg-result-section"><h2>Files</h2>{files.length ? <div className="cg-list">{files.map(item => <button key={item.id} type="button" onClick={() => (item.adaptive ? onDownloadAdaptive(item.id) : onDownloadLegacy(item.id)).catch(onNotice)}><strong>{item.name}</strong><span>Download ↓</span></button>)}</div> : <p>No downloadable files reported.</p>}</section>}
    </> : <div className="cg-empty"><h2>{run ? `${label(run.state)} · no final result yet` : 'No result selected'}</h2><p>{run ? 'The run is still being observed. Its result will appear here when the server accepts one.' : 'Run an analysis or open an item from history.'}</p></div>}
    {adaptive.events?.length ? <section className="cg-result-section cg-event-timeline"><span className="cg-eyebrow">RUN ACTIVITY</span><h2>Event timeline</h2><ol>{adaptive.events.map((event,index) => <li key={`${event.sequence ?? 'event'}-${index}`}><strong>{label(event.state)}</strong><span>Revision {event.revision ?? '—'}</span></li>)}</ol></section> : null}
  </section>;
}

function Clarification({adaptive,onNotice}) {
  const [answer,setAnswer] = useState('');
  const send = async event => {event.preventDefault(); try {await adaptive.answer(answer); setAnswer('');} catch(error) {onNotice(error);}};
  return <form className="cg-question" onSubmit={send}><h2>More information needed</h2><p>{adaptive.run.question?.text || 'Clarify the analysis request.'}</p><label>Your answer<input value={answer} onChange={event => setAnswer(event.target.value)}/></label><button className="cg-primary" disabled={!answer.trim() || adaptive.busy}>Send answer</button></form>;
}
