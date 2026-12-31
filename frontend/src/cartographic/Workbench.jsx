import { useCallback, useEffect, useMemo, useState } from 'react';
import { createProject, getMapLayers, getOutputManifest, getRequest, listProjectDataSources, listProjects, previewDataSource, runQuery, uploadFileByKind, downloadOutputFile } from '../api/client';
import { downloadAdaptiveArtifact, pinAdaptiveRun, getConversationPreferences, saveConversationPreferences, deleteConversationPreferences } from '../api/adaptive';
import { useAdaptiveRun } from '../adaptive/useAdaptiveRun';
import { getDataSourceId, getDataSourceKind, getDataSourceName, getDataSourceCrsLabel, normalizeDataSourceList } from '../lib/dataSources';
import { extractInlineGeoJsonLayers } from '../utils/geojsonLayers';
import MapCanvas from './MapCanvas';
import ResultsView from './ResultsView';
import './tokens.css';
import './workbench.css';

const routes = [['Map','map'],['Projects','folder-open'],['Data','layers'],['Analysis','workflow'],['Results','chart-no-axes-column'],['History','history'],['Account','user']];
const iconUrl = icon => `${import.meta.env.BASE_URL}icons/${icon}.svg`;
const asList = (value, key) => Array.isArray(value) ? value : Array.isArray(value?.[key]) ? value[key] : Array.isArray(value?.items) ? value.items : [];
const safeMessage = error => error?.status === 401 ? 'Your session expired. Sign in through your workspace to continue.' : error?.status === 403 ? 'You do not have permission for this action.' : error?.status === 409 ? 'The run changed. Refresh its status before continuing.' : error?.status === 429 ? 'The analysis queue is full. Try again later.' : 'The request could not be completed. Your current work is still here.';
const ready = item => ['ready','completed','available'].includes(String(item?.status || '').toLowerCase());
const host = globalThis.__SMART_SPATIAL_HOST__ || {};

export default function Workbench() {
  const [route,setRoute] = useState('Projects');
  const [projects,setProjects] = useState([]);
  const [project,setProject] = useState(null);
  const [data,setData] = useState([]);
  const [selectedId,setSelectedId] = useState('');
  const [query,setQuery] = useState('');
  const [projectName,setProjectName] = useState('');
  const [uploadKind,setUploadKind] = useState('vector');
  const [file,setFile] = useState(null);
  const [preview,setPreview] = useState(null);
  const [legacy,setLegacy] = useState(null);
  const [manifest,setManifest] = useState(null);
  const [layers,setLayers] = useState([]);
  const [history,setHistory] = useState([]);
  const [historyCursor,setHistoryCursor] = useState(null);
  const [selectedFeature,setSelectedFeature] = useState(null);
  const [busy,setBusy] = useState(false);
  const [loading,setLoading] = useState(true);
  const [notice,setNotice] = useState('');
  const notifyError = useCallback(error => setNotice(typeof error === 'string' ? error : safeMessage(error)),[]);
  const [pinned,setPinned] = useState(false);
  const adaptivePolicyReady = host.capabilities?.adaptiveRuns === true && ['analysis-runs.read','analysis-runs.execute','analysis-runs.export','analysis-runs.respond'].every(action => host.policy?.[action] === true);
  const canCancelAdaptive = host.policy?.['analysis-runs.cancel'] === true;
  const [mobileMoreOpen,setMobileMoreOpen] = useState(false);
  const adaptive = useAdaptiveRun({...host.capabilities,adaptiveRuns:adaptivePolicyReady});
  const selected = data.find(item => getDataSourceId(item) === selectedId) || null;
  const output = adaptive.available && adaptive.result ? adaptive.result : legacy;
  const outputLayers = useMemo(() => adaptive.result?.layers || layers, [adaptive.result,layers]);

  useEffect(() => {
    let active = true;
    listProjects().then(p => {
      if (!active) return;
      const items = asList(p,'projects'); setProjects(items); setProject(items[0] || null);
    }).catch(error => { if (active) setNotice(safeMessage(error)); }).finally(() => { if (active) setLoading(false); });
    return () => {active = false;};
  },[]);

  useEffect(() => {
    let active = true;
    if (host.capabilities?.scopedHistory !== true || typeof host.listHistory !== 'function') return () => {active=false;};
    host.listHistory({project_id:project?.project_id || null,cursor:null}).then(page => {
      if (active) {setHistory(asList(page,'items'));setHistoryCursor(typeof page?.next_cursor === 'string' ? page.next_cursor : null);}
    }).catch(error => {if (active) setNotice(safeMessage(error));});
    return () => {active=false;};
  },[project?.project_id]);

  useEffect(() => {
    let active = true;
    if (!project?.project_id) return () => {active=false;};
    listProjectDataSources(project.project_id).then(value => {
      if (active) setData(normalizeDataSourceList(asList(value,'data_sources')));
    }).catch(error => {if (active) setNotice(safeMessage(error));});
    return () => {active=false;};
  },[project?.project_id]);

  const refreshData = async () => {
    if (!project?.project_id) return;
    setData(normalizeDataSourceList(asList(await listProjectDataSources(project.project_id),'data_sources')));
  };
  const create = async event => {
    event.preventDefault(); if (!projectName.trim()) return;
    setBusy(true); setNotice('');
    try {const created = await createProject({name:projectName.trim()}); setProjects(previous => [...previous,created]); setData([]); setSelectedId(''); setPreview(null); setProject(created); setProjectName('');}
    catch(error) {setNotice(safeMessage(error));} finally {setBusy(false);}
  };
  const upload = async event => {
    event.preventDefault(); if (!file || !project?.project_id) return;
    setBusy(true); setNotice('');
    try {const item = await uploadFileByKind(uploadKind,file,project.project_id); await refreshData(); setSelectedId(getDataSourceId(item)); setFile(null);}
    catch(error) {setNotice(safeMessage(error));} finally {setBusy(false);}
  };
  const inspect = async item => {
    setSelectedId(getDataSourceId(item)); setBusy(true); setNotice('');
    try {setPreview(await previewDataSource(getDataSourceId(item)));}
    catch(error) {setNotice(safeMessage(error));} finally {setBusy(false);}
  };
  const run = async event => {
    event.preventDefault(); if (busy || !project?.project_id || !selected || !query.trim() || !ready(selected)) return;
    setBusy(true); setNotice('');
    try {
      if (adaptive.available) {
        if (getDataSourceKind(selected) !== 'vector') throw new Error('Adaptive analysis requires a ready vector dataset.');
        setLegacy(null); setManifest(null); setLayers([]);
        const submission = {query:query.trim(),inputs:{source:{upload_ref:selectedId}},conversation_id:crypto.randomUUID()};
        const value = await adaptive.submit(submission,crypto.randomUUID());
        if (value) setRoute('Results');
      } else {
        const reference = getDataSourceKind(selected) === 'raster' ? 'raster_ref' : 'vector_ref';
        const result = await runQuery({query:query.trim(),request_id:crypto.randomUUID(),inputs:{[reference]:selectedId},metadata:{project_id:project.project_id,selected_upload_id:selectedId}});
        setLegacy(result); setManifest(null);
        const inline = extractInlineGeoJsonLayers(result);
        if (inline.layers?.length) setLayers(inline.layers);
        if (result?.request_id) {
          const [mapped,files] = await Promise.allSettled([getMapLayers(result.request_id),getOutputManifest(result.request_id)]);
          if (mapped.status === 'fulfilled' && Array.isArray(mapped.value?.layers)) setLayers(mapped.value.layers);
          if (files.status === 'fulfilled') setManifest(files.value);
          else setNotice(safeMessage(files.reason));
          setHistory(previous => [{request_id:result.request_id,status:'completed',query:query.trim()},...previous]);
        }
        setRoute('Results');
      }
    } catch(error) {setNotice(error?.message === 'Adaptive analysis requires a ready vector dataset.' ? error.message : safeMessage(error));}
    finally {setBusy(false);}
  };
  const openHistory = async item => {
    if (item?.run_id) {
      setBusy(true);setLegacy(null);setManifest(null);setLayers([]);setNotice('');
      try {await adaptive.openRun(item.run_id);setRoute('Results');}
      catch(error) {setNotice(safeMessage(error));} finally {setBusy(false);}
      return;
    }
    if (!item?.request_id) return;
    setBusy(true); setNotice('');
    try {
      const detail = await getRequest(item.request_id);
      setLegacy(detail?.production_response || detail?.response || detail?.result || detail);
      const [mapped,files] = await Promise.all([getMapLayers(item.request_id),getOutputManifest(item.request_id)]);
      setLayers(Array.isArray(mapped?.layers) ? mapped.layers : []); setRoute('Results');
      setManifest(files);
    } catch(error) {setNotice(safeMessage(error));} finally {setBusy(false);}
  };
  const togglePin = async () => {try {await pinAdaptiveRun(adaptive.run.run_id,!pinned); setPinned(!pinned);} catch(error) {setNotice(safeMessage(error));}};
  const mapLayers = outputLayers.map((item,index) => ({...item,id:String(item.id || index),name:item.name || item.title || `Layer ${index+1}`}));

  return <div className="cg-app" dir="ltr">
    <aside className="cg-rail" aria-label="Main navigation"><div className="cg-mark" aria-label="Smart Spatial System">S<span>³</span></div><nav>{routes.map(([name,icon]) => <button key={name} type="button" className={route === name ? 'active' : ''} onClick={() => setRoute(name)} aria-current={route === name ? 'page' : undefined}><img src={iconUrl(icon)} alt=""/><span>{name}</span></button>)}</nav><div className="cg-rail-foot">GIS<br/>WORKSPACE</div></aside>
    <div className="cg-body"><header className="cg-top"><div><span className="cg-eyebrow">SMART SPATIAL SYSTEM</span><strong>{project?.name || 'Your workspace'}</strong></div><div className="cg-top-right"><span className="cg-private">● Private workspace</span><button type="button" onClick={() => setRoute('Account')} aria-label="Account"><img src={iconUrl('user')} alt=""/></button></div></header>
      {notice && <div role="alert" className="cg-notice">{notice}<button type="button" onClick={() => setNotice('')} aria-label="Dismiss message">×</button></div>}
      <main className="cg-main">
        {route === 'Projects' && <section className="cg-page"><div className="cg-page-head"><div><span className="cg-eyebrow">WORKSPACE</span><h1>Projects</h1><p>Choose the space where your data and analysis belong.</p></div></div><form className="cg-inline-form" onSubmit={create}><label>Project name<input value={projectName} onChange={event => setProjectName(event.target.value)} placeholder="New project name"/></label><button className="cg-primary" disabled={busy || !projectName.trim()}>Create project</button></form>{loading ? <p>Loading projects…</p> : projects.length ? <div className="cg-card-grid">{projects.map(item => <button type="button" className={`cg-project-card ${project?.project_id === item.project_id ? 'selected' : ''}`} key={item.project_id} onClick={() => {setData([]); setSelectedId(''); setPreview(null); setProject(item); setRoute('Map');}}><span className="cg-project-art">◈</span><strong>{item.name || item.title || 'Untitled project'}</strong><small>{item.description || 'Open spatial workspace'}</small></button>)}</div> : <div className="cg-empty"><h2>No projects yet</h2><p>Create a project to organize datasets and runs.</p></div>}</section>}
        {route === 'Data' && <section className="cg-page"><div className="cg-page-head"><div><span className="cg-eyebrow">PROJECT DATA</span><h1>Data catalog</h1><p>{project?.name || 'Select a project to manage data.'}</p></div></div><form className="cg-upload" onSubmit={upload}><label>Data type<select value={uploadKind} onChange={event => setUploadKind(event.target.value)}><option value="vector">Vector</option><option value="raster">Raster</option></select></label><label>Choose file<input type="file" accept={uploadKind === 'vector' ? '.json,.geojson,.csv,.gpkg,.zip' : '.tif,.tiff'} onChange={event => setFile(event.target.files?.[0] || null)}/></label><button className="cg-primary" disabled={!project || !file || busy}>Upload data</button></form>{data.length ? <div className="cg-table-wrap"><table><thead><tr><th>Dataset</th><th>Type</th><th>CRS</th><th>Status</th><th></th></tr></thead><tbody>{data.map(item => <tr key={getDataSourceId(item)}><td><strong>{getDataSourceName(item)}</strong></td><td>{getDataSourceKind(item)}</td><td>{getDataSourceCrsLabel(item) || 'Unknown'}</td><td><span className={`cg-status ${ready(item) ? 'ready' : ''}`}>{item.status || 'Unknown'}</span></td><td><button type="button" onClick={() => inspect(item)}>Inspect</button></td></tr>)}</tbody></table></div> : <div className="cg-empty"><h2>No data in this project</h2><p>Upload a supported spatial file to inspect it here.</p></div>}{preview && <section className="cg-inspect"><h2>Dataset inspection</h2><p>{selected && getDataSourceName(selected)}</p><dl><div><dt>CRS</dt><dd>{selected && getDataSourceCrsLabel(selected) || 'Unknown'}</dd></div><div><dt>Features</dt><dd>{selected?.feature_count ?? 'Unknown'}</dd></div><div><dt>Readiness</dt><dd>{selected?.status || 'Unknown'}</dd></div></dl><button type="button" onClick={() => setRoute('Analysis')}>Use in analysis</button></section>}</section>}
        {route === 'Analysis' && <section className="cg-page cg-analysis"><div className="cg-page-head"><div><span className="cg-eyebrow">SPATIAL INTELLIGENCE</span><h1>Build an analysis</h1><p>Bind your question to a specific project dataset.</p></div><span className="cg-mode">{adaptivePolicyReady ? 'Adaptive analysis' : 'Standard analysis'}</span></div><form onSubmit={run} className="cg-analysis-form"><label>Input dataset<select aria-label="Input dataset" value={selectedId} onChange={event => setSelectedId(event.target.value)}><option value="">Select data</option>{data.map(item => <option key={getDataSourceId(item)} value={getDataSourceId(item)}>{getDataSourceName(item)} · {getDataSourceKind(item)} · {item.status || 'unknown'}</option>)}</select></label><label>What would you like to analyze?<textarea value={query} onChange={event => setQuery(event.target.value)} rows="5" placeholder="Describe the spatial result you need"/></label><div className="cg-analysis-action"><p>{selected ? `${getDataSourceName(selected)} · ${getDataSourceCrsLabel(selected) || 'CRS unknown'}` : 'Select a ready dataset before running.'}</p><button className="cg-primary" disabled={busy || adaptive.busy || !project || !selected || !ready(selected) || !query.trim() || (adaptivePolicyReady && getDataSourceKind(selected) !== 'vector')}>{busy || adaptive.busy ? 'Submitting…' : 'Run analysis'}</button></div></form>{adaptivePolicyReady && <div className="cg-explain">Adaptive runs can ask for clarification and may finish with partial coverage. Their status comes from the server.</div>}{host.capabilities?.adaptiveRuns === true && !adaptivePolicyReady && <div className="cg-explain" role="status">Adaptive analysis is unavailable until the workspace grants read and execute access.</div>}</section>}
        {route === 'Map' && <section className="cg-map-page"><div className="cg-map-heading"><div><span className="cg-eyebrow">MAP WORKSPACE</span><h1>{project?.name || 'Map'}</h1></div><button type="button" onClick={() => setRoute('Analysis')}>Build analysis →</button></div><MapCanvas layers={mapLayers} basemap={host.basemap} onSelect={setSelectedFeature}/>{selectedFeature && <aside className="cg-feature"><h2>Selected feature</h2><dl>{Object.entries(selectedFeature.properties || {}).slice(0,20).map(([key,value]) => <div key={key}><dt>{key}</dt><dd>{String(value ?? '—')}</dd></div>)}</dl></aside>}</section>}
        {route === 'Results' && <ResultsView adaptive={{...adaptive,available:adaptivePolicyReady,cancelAllowed:canCancelAdaptive}} output={output} manifest={manifest} mapLayers={mapLayers} onMap={() => setRoute('Map')} onDownloadAdaptive={id => downloadAdaptiveArtifact(adaptive.run.run_id,id)} onDownloadLegacy={name => downloadOutputFile(output.request_id,name)} onPin={togglePin} onRevise={(requirements,querySpec) => adaptive.reviseGoal(requirements,querySpec)} revisionAllowed={host.capabilities?.goalRevisions === true && host.policy?.['analysis-runs.execute'] === true} pinned={pinned} onNotice={error => setNotice(typeof error === 'string' ? error : safeMessage(error))}/>}
        {route === 'History' && <section className="cg-page"><div className="cg-page-head"><div><span className="cg-eyebrow">RECENT ACTIVITY</span><h1>History</h1><p>{project?.name ? `Scoped to ${project.name}.` : 'Choose a project to view its history.'}</p></div></div>{history.length ? <div className="cg-list">{history.map((item,index) => <button type="button" key={item.request_id || item.run_id || index} onClick={() => openHistory(item)}><strong>{item.query || item.request_id || item.run_id || 'Request'}</strong><span>{item.status || item.state || 'Unknown'}</span></button>)}</div> : <div className="cg-empty"><h2>{host.capabilities?.scopedHistory === true ? 'No history in this project' : 'Project history is unavailable'}</h2><p>{host.capabilities?.scopedHistory === true ? 'Completed requests and runs will appear here.' : 'The workspace has not connected the scoped history service.'}</p></div>}{historyCursor && <button type="button" onClick={async () => {try {const page = await host.listHistory({project_id:project?.project_id || null,cursor:historyCursor});setHistory(previous => [...previous,...asList(page,'items')]);setHistoryCursor(typeof page?.next_cursor === 'string' ? page.next_cursor : null);} catch(error) {setNotice(safeMessage(error));}}}>Load more</button>}</section>}
        {route === 'Account' && <section className="cg-page"><div className="cg-page-head"><div><span className="cg-eyebrow">WORKSPACE ACCESS</span><h1>Account</h1><p>Identity and permissions are managed by your host workspace.</p></div></div><div className="cg-account"><h2>{host.profile?.displayName || 'Private workspace'}</h2><p>{host.profile?.email || 'Account details are unavailable in this workspace.'}</p>{host.accountUrl && <a href={host.accountUrl}>Open account settings ↗</a>}{host.signOut && <button type="button" onClick={() => {adaptive.reset(); host.signOut();}}>Sign out</button>}<div className="cg-account-divider"/><h3>Analysis availability</h3><p>Adaptive analysis: {adaptive.available ? 'Available' : 'Not enabled by this workspace'}</p>{host.capabilities?.conversationPreferences === true && host.policy?.['analysis-runs.execute'] === true && adaptive.run?.conversation_id && <ConversationPreferencesPanel conversationId={adaptive.run.conversation_id} onNotice={notifyError}/>}</div></section>}
      </main>
    </div><nav className="cg-mobile-nav" aria-label="Mobile navigation">{routes.slice(0,4).map(([name,icon]) => <button type="button" key={name} onClick={() => setRoute(name)} aria-current={route === name ? 'page' : undefined}><img src={iconUrl(icon)} alt=""/><span>{name}</span></button>)}<button type="button" aria-label="More workspace views" onClick={() => setMobileMoreOpen(value => !value)} aria-expanded={mobileMoreOpen}><img src={iconUrl('menu')} alt=""/><span>More</span></button>{mobileMoreOpen && <div className="cg-mobile-more" role="menu">{['Results','History'].map(name => <button key={name} type="button" role="menuitem" onClick={() => {setRoute(name);setMobileMoreOpen(false);}}>{name}</button>)}</div>}</nav>
  </div>;
}

function ConversationPreferencesPanel({conversationId,onNotice}) {
  const [values,setValues] = useState({preferred_unit:'metric',preferred_language:'en',preferred_output_format:'geojson'});
  const [busy,setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    getConversationPreferences(conversationId).then(response => {if (active && response?.preferences) setValues(current => ({...current,...response.preferences}));}).catch(onNotice);
    return () => {active = false;};
  },[conversationId,onNotice]);
  const save = async event => {
    event.preventDefault(); setBusy(true);
    try {await saveConversationPreferences({conversation_id:conversationId,preferences:values});}
    catch(error) {onNotice(error);} finally {setBusy(false);}
  };
  const optOut = async () => {
    setBusy(true);
    try {await saveConversationPreferences({conversation_id:conversationId,preferences:{},opt_out:true});}
    catch(error) {onNotice(error);} finally {setBusy(false);}
  };
  const clear = async () => {
    setBusy(true);
    try {await deleteConversationPreferences(conversationId);}
    catch(error) {onNotice(error);} finally {setBusy(false);}
  };
  return <section className="cg-preferences"><h3>Conversation preferences</h3><p>Preferences apply to this conversation only.</p><form onSubmit={save}><label>Measurement units<select value={values.preferred_unit} onChange={event => setValues({...values,preferred_unit:event.target.value})}><option value="metric">Metric</option><option value="imperial">Imperial</option></select></label><label>Language<select value={values.preferred_language} onChange={event => setValues({...values,preferred_language:event.target.value})}><option value="en">English</option></select></label><label>Preferred output<select value={values.preferred_output_format} onChange={event => setValues({...values,preferred_output_format:event.target.value})}><option value="geojson">GeoJSON</option><option value="csv">CSV</option></select></label><div className="cg-button-row"><button className="cg-primary" disabled={busy}>Save preferences</button><button type="button" disabled={busy} onClick={optOut}>Opt out</button><button type="button" disabled={busy} onClick={clear}>Clear saved preferences</button></div></form></section>;
}
