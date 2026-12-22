import { useCallback, useEffect, useRef, useState } from 'react';
import { submitAdaptiveRun, getAdaptiveRun, getAdaptiveEvents, getAdaptiveResult, answerAdaptiveQuestion, cancelAdaptiveRun } from '../api/adaptive';

const terminal = new Set(['succeeded','partially_succeeded','failed','blocked','cancelled']);
const publicRun = value => value && Object.fromEntries(['run_id','state','revision','question','reason','coverage','submitted_at'].filter(key => Object.hasOwn(value,key)).map(key => [key,value[key]]));
const validInputs = inputs => inputs && typeof inputs === 'object' && !Array.isArray(inputs) && Object.keys(inputs).length > 0 && Object.values(inputs).every(value => value && Object.keys(value).length === 1 && typeof value.upload_ref === 'string' && /^[A-Za-z0-9_-]{1,200}$/.test(value.upload_ref));

export function useAdaptiveRun(capabilities = {}) {
  const available = capabilities.adaptiveRuns === true;
  const [run,setRun] = useState(null);
  const [result,setResult] = useState(null);
  const [events,setEvents] = useState([]);
  const [error,setError] = useState(null);
  const [busy,setBusy] = useState(false);
  const [observing,setObserving] = useState(true);
  const epoch = useRef(0);
  const abort = useRef(null);
  const runRef = useRef(null);
  const eventCursor = useRef(0);
  const stop = useCallback(() => { epoch.current += 1; abort.current?.abort(); abort.current = null; },[]);
  const applyRun = value => { const projected = publicRun(value); runRef.current = projected; setRun(projected); };

  const refresh = useCallback(async () => {
    const id = runRef.current?.run_id;
    if (!available || !id) return;
    const token = ++epoch.current;
    abort.current?.abort();
    const controller = new AbortController(); abort.current = controller;
    try {
      const detail = await getAdaptiveRun(id,controller.signal);
      if (token !== epoch.current) return;
      applyRun(detail);
      const items = await getAdaptiveEvents(id,eventCursor.current,100,controller.signal);
      if (token !== epoch.current) return;
      if (Array.isArray(items) && items.length) {
        eventCursor.current = items.at(-1).sequence;
        setEvents(previous => [...previous,...items.map(item => Object.fromEntries(['sequence','state','revision'].filter(key => Object.hasOwn(item,key)).map(key => [key,item[key]])))]);
      }
      if (terminal.has(detail.state)) {
        const final = await getAdaptiveResult(id,controller.signal);
        if (token === epoch.current) setResult(final);
      }
      if (token === epoch.current) setError(null);
    } catch (failure) { if (token === epoch.current && failure.name !== 'AbortError') setError(failure); }
  },[available]);

  useEffect(() => {
    if (!available || !observing || !run?.run_id || terminal.has(run.state)) return undefined;
    const timer = setInterval(refresh,3000);
    return () => clearInterval(timer);
  },[available,observing,run?.run_id,run?.state,refresh]);
  useEffect(() => () => stop(),[stop]);

  const submit = async (submission,key) => {
    if (!available) throw new Error('Adaptive analysis is unavailable.');
    if (!validInputs(submission?.inputs)) throw new Error('Select valid vector uploads before running analysis.');
    stop(); setBusy(true); setError(null); setEvents([]); setResult(null); eventCursor.current = 0;
    try {
      const detail = await submitAdaptiveRun(submission,key);
      applyRun(detail); setObserving(true);
      await refreshCurrent(detail.run_id);
      return publicRun(detail);
    } catch (failure) { setError(failure); throw failure; }
    finally { setBusy(false); }
  };
  const refreshCurrent = async id => { runRef.current = {run_id:id}; await refresh(); };
  const answer = async text => {
    const current = runRef.current;
    if (current?.state !== 'waiting_for_input' || !current.question?.question_id || !Number.isSafeInteger(current.revision)) throw new Error('No current question to answer.');
    if (typeof text !== 'string' || !text.trim()) throw new Error('Enter an answer.');
    setBusy(true);
    try { const next = await answerAdaptiveQuestion(current.run_id,{question_id:current.question.question_id,expected_revision:current.revision,answer:{text:text.trim()}}); applyRun(next); await refresh(); return publicRun(next); }
    catch (failure) { setError(failure); if (failure.status === 409) await refresh(); throw failure; }
    finally { setBusy(false); }
  };
  const cancel = async () => {
    const current = runRef.current;
    if (!current || terminal.has(current.state)) return;
    setBusy(true);
    try { const next = await cancelAdaptiveRun(current.run_id); applyRun(next); return publicRun(next); }
    catch (failure) { setError(failure); throw failure; }
    finally { setBusy(false); }
  };
  const reset = () => { stop(); runRef.current = null; eventCursor.current = 0; setRun(null); setEvents([]); setResult(null); setError(null); };
  return {available,run,result,events,error,busy,observing,submit,refresh,answer,cancel,stopObserving:() => { stop(); setObserving(false); },resumeObserving:() => { setObserving(true); refresh(); },reset};
}
